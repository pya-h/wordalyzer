import io
import os
import re
import dash
from dash import dcc, html
from dash.dependencies import Input, Output
from flask import jsonify, request, send_file
import pandas as pd
from models.word import Word, Comment
from shared import sort_by_y

ILLEGAL_EXCEL_CHARS_RE = re.compile(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]")
SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _normalize_marker(marker):
    return marker if marker and marker.lower() != 'none' else None


def _safe_export_stem(name):
    return SAFE_FILENAME_RE.sub("_", name or "").strip("_") or "dataset"


class Dashboard:
    def __init__(self, graph_words_title="", graph_words_type="bar", graph_timeline_type="line",
                 data_name="Unknown") -> None:

        self.dashboard = dash.Dash(__name__)
        self.dataset = None
        self.marker = '#'
        self.tx, self.ty = self.extract_dataset(0, '#')
        self.x, self.y = sort_by_y(self.tx, self.ty)
        self.graph_words_title = graph_words_title
        self.graph_words_type = graph_words_type
        self.graph_timeline_type = graph_timeline_type
        self.data_name = os.path.splitext(data_name)[0] or "dataset"
        self.dashboard.layout = self.create_layout()
        self.handle_preference_change_event()
        self.handle_marker_change_event()
        self.handle_table_render_event()
        self.handle_timeline_word_select_event()
        self.handle_excel_export_route()

    def extract_dataset(self, limit, marker=None):
        self.dataset = Word.most_used(limit=int(limit), marker=_normalize_marker(marker))
        if type(self.dataset) is dict:
            return list(self.dataset.keys()), list(self.dataset.values())
        return self.dataset

    def _build_marker_stats_children(self, marker):
        word_stats = Word.summary(marker)
        top_word, top_count = word_stats["top_word"]
        top_label = f"top: {top_word} ({top_count:,})" if top_word else "no matching tokens"
        marker_label = f"Marker '{marker}' Words" if marker else "All Words"
        return [
            html.Div(marker_label, className="stat-label"),
            html.Div(f"{word_stats['unique_words']:,} unique", className="stat-value"),
            html.Div(f"{word_stats['total_tokens']:,} total · {top_label}", className="stat-sub"),
        ]

    def create_layout(self):
        summary = Comment.summary()
        return html.Div(
            className="container",
            children=[
                dcc.Store(id="table-words-data"),
                dcc.Store(id="table-render-ack"),
                dcc.Store(id="selected-word-store"),
                html.Button(id="timeline-trigger-btn", type="button", n_clicks=0, style={"display": "none"}),
                html.Div(
                    className="title",
                    children=[
                        html.H1(children="Statistics & Timelines"),
                        html.P(
                            children=f"Dataset: {self.data_name} — Word and hashtag frequency, sentiment summary, and usage timelines."
                        ),
                    ]
                ),
                html.Div(
                    className="stats-grid",
                    children=[
                        html.Div(className="stat-card", children=[
                            html.Div("Comments", className="stat-label"),
                            html.Div(f"{summary['total_comments']:,}", className="stat-value"),
                            html.Div(f"{summary['unique_authors']:,} unique authors", className="stat-sub"),
                        ]),
                        html.Div(className="stat-card", children=[
                            html.Div("Total Likes", className="stat-label"),
                            html.Div(f"{summary['total_likes']:,}", className="stat-value"),
                            html.Div(f"{summary['avg_likes']:.1f} avg / comment", className="stat-sub"),
                        ]),
                        html.Div(className="stat-card", children=[
                            html.Div("Sentiment Breakdown", className="stat-label"),
                            html.Div(
                                f"+{summary['positive_count']} / {summary['neutral_count']} / -{summary['negative_count']}",
                                className="stat-value",
                            ),
                            html.Div(f"unweighted avg {summary['unweighted_score']:.4f}", className="stat-sub"),
                        ]),
                        html.Div(
                            id="marker-stats-card",
                            className="stat-card",
                            children=self._build_marker_stats_children(self.marker),
                        ),
                    ],
                ),
                html.Hr(className="separator"),
                html.Div(
                    className="controls-row",
                    children=[
                        html.Div(
                            className="control-group",
                            children=[
                                html.Div(children="Limit", className="control-label"),
                                dcc.Dropdown(
                                    id="limit-filter",
                                    options=[5, 10, 15, 20, 25, 30, 35, 40, 45, 50],
                                    value=10,
                                    clearable=False,
                                    className="preference-drop-down",
                                ),
                            ],
                        ),
                        html.Div(
                            className="control-group",
                            children=[
                                html.Div(children="Marker Character", className="control-label"),
                                dcc.Dropdown(
                                    id="marker-char",
                                    options=['None', '#', '$', '!', '@', '%', '^', '&', '*', '(', '_', '-', '~', '.'],
                                    value='#',
                                    clearable=False,
                                    className="preference-drop-down",
                                ),
                            ],
                        ),
                    ],
                ),
                html.Div(
                    id="table-progress-wrapper",
                    className="table-progress-wrapper",
                    style={"display": "none"},
                    children=[
                        html.Div(
                            className="table-progress-header",
                            children=[
                                html.Span("Rendering words table...", id="table-progress-label"),
                                html.Span("0%", id="table-progress-percent"),
                            ],
                        ),
                        html.Div(
                            className="table-progress-track",
                            children=[
                                html.Div(id="table-progress-fill", className="table-progress-fill"),
                            ],
                        ),
                    ],
                ),
                dcc.Graph(id="words-chart"),
                html.Hr(className="separator"),
                html.H2(className="score-average",
                        children=f"Weighted score average: {summary['weighted_score']:.4f}"),
                dcc.Graph(id="timeline-chart", figure={
                    "data": [
                        {
                            "x": [],
                            "y": [],
                            "type": self.graph_timeline_type,
                        },
                    ],
                    "layout": {"title": ""},
                },
                          ),
                html.Table(id="tableWords", className="table-words", children=[
                    html.Thead(
                        html.Tr(children=[html.Th(
                            html.Button(id="btnSaveTable", type="button", className="download-button",
                                        title="Export table",
                                        children=html.I(className="fas fa-cloud-upload-alt"))
                        ), html.Th("Word"), html.Th("Iterations"), html.Th("Word"), html.Th("Iterations"), ]),
                    ),
                    html.Tbody(id="tableWordsBody")
                ]),
                html.Div(
                    id="export-modal",
                    className="export-modal-backdrop",
                    style={"display": "none"},
                    children=[
                        html.Div(
                            className="export-modal-dialog",
                            children=[
                                html.Div(
                                    className="export-modal-header",
                                    children=[
                                        html.H3("Export Word Table", className="export-modal-title"),
                                        html.Button(
                                            "×",
                                            id="btnCloseExportModal",
                                            type="button",
                                            className="export-modal-close",
                                            title="Close",
                                        ),
                                    ],
                                ),
                                html.P(
                                    "Choose how you want to save the current word table.",
                                    id="export-modal-subtitle",
                                    className="export-modal-subtitle",
                                ),
                                html.Div(
                                    className="export-options-row",
                                    children=[
                                        html.Button(
                                            id="btnExportImage",
                                            type="button",
                                            className="export-option-button",
                                            children=[
                                                html.I(className="fas fa-image"),
                                                html.Span("Image (.png)"),
                                            ],
                                        ),
                                        html.Button(
                                            id="btnExportExcel",
                                            type="button",
                                            className="export-option-button export-option-excel",
                                            children=[
                                                html.I(className="fas fa-file-excel"),
                                                html.Span("Excel (.xlsx)"),
                                            ],
                                        ),
                                    ],
                                ),
                                html.Div(
                                    id="export-progress-wrapper",
                                    className="export-progress-wrapper",
                                    style={"display": "none"},
                                    children=[
                                        html.Div(
                                            className="table-progress-header",
                                            children=[
                                                html.Span("Preparing export...", id="export-progress-label"),
                                                html.Span("0%", id="export-progress-percent"),
                                            ],
                                        ),
                                        html.Div(
                                            className="table-progress-track",
                                            children=[
                                                html.Div(id="export-progress-fill", className="table-progress-fill"),
                                            ],
                                        ),
                                    ],
                                ),
                                html.Div(
                                    id="export-status-message",
                                    className="export-status-message",
                                    style={"display": "none"},
                                ),
                            ],
                        ),
                    ],
                ),
            ]
        )

    def handle_preference_change_event(self):
        @self.dashboard.callback(
            [Output("words-chart", "figure")],
            [Input("limit-filter", "value"), Input("marker-char", "value")],
        )
        def update_chart_by_new_prefs(limit, marker):
            self.marker = _normalize_marker(marker)
            self.x, self.y = self.extract_dataset(limit, self.marker)

            return {
                       "data": [
                           {
                               "x": self.x,
                               "y": self.y,
                               "type": self.graph_words_type,
                           },
                       ],
                       "layout": {"title": self.graph_words_title},
                   },

    def handle_marker_change_event(self):
        @self.dashboard.callback(
            [Output("table-words-data", "data"), Output("marker-stats-card", "children")],
            [Input("marker-char", "value")],
        )
        def update_table_words_by_marker_change(marker):
            active_marker = _normalize_marker(marker)
            self.marker = active_marker
            self.tx, self.ty = self.extract_dataset(0, active_marker)
            payload = {
                "dataset": self.data_name,
                "marker": active_marker,
                "items": [[word, count] for word, count in zip(self.tx, self.ty)],
            }
            return payload, self._build_marker_stats_children(active_marker)

    def handle_table_render_event(self):
        # render large word tables in js chunks so dash/react does not block the main thread
        self.dashboard.clientside_callback(
            """
            function(payload) {
                if (window.renderWordalyzerTable && payload) {
                    window.renderWordalyzerTable(payload);
                }
                return window.dash_clientside.no_update;
            }
            """,
            Output("table-render-ack", "data"),
            [Input("table-words-data", "data")],
        )

    def handle_timeline_word_select_event(self):
        self.dashboard.clientside_callback(
            """
            function(nClicks) {
                if (!nClicks || !window.__wordalyzerPendingWord) {
                    return window.dash_clientside.no_update;
                }
                return {
                    word: window.__wordalyzerPendingWord.word,
                    marker: window.__wordalyzerPendingWord.marker,
                    seq: nClicks
                };
            }
            """,
            Output("selected-word-store", "data"),
            [Input("timeline-trigger-btn", "n_clicks")],
            prevent_initial_call=True,
        )

        @self.dashboard.callback(
            [Output("timeline-chart", "figure")],
            [Input("selected-word-store", "data")],
        )
        def change_word_timeline(selection):
            if isinstance(selection, dict) and selection.get("word"):
                word = selection["word"]
                marker = _normalize_marker(selection.get("marker"))
                dataset = Word.timeline(word, marker)
                return {
                    "data": [
                        {
                            "x": list(dataset.keys()),
                            "y": list(dataset.values()),
                            "type": self.graph_timeline_type,
                        }
                    ],
                    "layout": {"title": f"{word}'s timeline"},
                },

            return {
                       "data": [
                           {
                               "x": [],
                               "y": [],
                               "type": self.graph_timeline_type,
                           },
                       ],
                       "layout": {"title": "Select a word to show its timeline:"},
                   },

    def handle_excel_export_route(self):
        @self.dashboard.server.route("/export/excel")
        def export_table_as_excel():
            if "marker" in request.args:
                requested_marker = _normalize_marker(request.args.get("marker"))
            else:
                requested_marker = self.marker

            if requested_marker == self.marker and self.tx is not None:
                words, counts = self.tx, self.ty
            else:
                words, counts = self.extract_dataset(0, requested_marker)

            if not words:
                return jsonify({"error": "No words available to export."}), 400

            clean_words = [ILLEGAL_EXCEL_CHARS_RE.sub("", str(word)) for word in words]
            data_frame = pd.DataFrame({"Word": clean_words, "Iterations": counts})
            buffer = io.BytesIO()
            data_frame.to_excel(buffer, index=False)
            buffer.seek(0)

            stem = _safe_export_stem(self.data_name)
            return send_file(
                buffer,
                mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                as_attachment=True,
                download_name=f"{stem}-words.xlsx",
            )

    def run(self, port=8000, debug=False):
        self.dashboard.run_server("127.0.0.1", port, debug=debug)
