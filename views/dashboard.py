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
    def __init__(self, graph_words_title="", graph_words_type="bar", graph_timeline_type="scatter",
                 data_name="Unknown") -> None:

        self.dashboard = dash.Dash(__name__)
        self.dataset = None
        self.marker = '#'
        self.table_marker = '#'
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

    def _build_words_figure(self, x_values, y_values):
        has_data = bool(x_values)
        layout = {
            "title": {"text": self.graph_words_title} if self.graph_words_title else None,
            "font": {
                "family": "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
                "color": "#334155",
            },
            "paper_bgcolor": "rgba(0,0,0,0)",
            "plot_bgcolor": "rgba(0,0,0,0)",
            "margin": {"l": 48, "r": 20, "t": 32 if self.graph_words_title else 14, "b": 60},
            "xaxis": {"showgrid": False, "linecolor": "#e2e8f0", "tickfont": {"size": 12}},
            "yaxis": {
                "gridcolor": "#f1f5f9",
                "zerolinecolor": "#e2e8f0",
                "rangemode": "tozero",
                "tickfont": {"size": 12},
            },
            "hoverlabel": {"bgcolor": "#0f172a", "font": {"color": "#ffffff"}},
            "annotations": [] if has_data else [{
                "text": "No matching tokens for the active marker",
                "xref": "paper",
                "yref": "paper",
                "x": 0.5,
                "y": 0.5,
                "showarrow": False,
                "font": {"size": 13, "color": "#94a3b8"},
            }],
        }
        return {
            "data": [
                {
                    "x": x_values,
                    "y": y_values,
                    "type": self.graph_words_type,
                    "marker": {
                        "color": "#2563eb",
                        "line": {"color": "#1d4ed8", "width": 1},
                    },
                    "hovertemplate": "<b>%{x}</b><br>Count: %{y:,}<extra></extra>",
                },
            ],
            "layout": layout,
        }

    def _build_timeline_figure(self, x_values=None, y_values=None,
                               title_text="Select a word from the table",
                               empty_message="Click any word pill on the left to plot occurrences over time"):
        has_data = bool(x_values)
        # plotly recognizes "scatter" rather than "line" for line charts
        trace_type = "scatter" if self.graph_timeline_type == "line" else self.graph_timeline_type
        trace = {
            "x": x_values or [],
            "y": y_values or [],
            "type": trace_type,
            "hovertemplate": "%{x}<br>Occurrences: %{y:,}<extra></extra>",
        }
        if trace_type == "scatter":
            trace.update({
                "mode": "lines+markers",
                "line": {"color": "#0284c7", "width": 2.5, "shape": "spline"},
                "marker": {"color": "#2563eb", "size": 6},
                "fill": "tozeroy",
                "fillcolor": "rgba(37, 99, 235, 0.08)",
            })

        # omit layout.transition because plotly transition_axes corrupts linear-to-date range changes
        layout = {
            "title": {
                "text": title_text,
                "font": {"size": 14, "color": "#0f172a" if has_data else "#64748b"},
                "x": 0.02,
                "xanchor": "left",
            },
            "font": {
                "family": "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
                "color": "#334155",
            },
            "paper_bgcolor": "rgba(0,0,0,0)",
            "plot_bgcolor": "rgba(0,0,0,0)",
            "margin": {"l": 44, "r": 18, "t": 44, "b": 52},
            "xaxis": {"showgrid": False, "linecolor": "#e2e8f0", "tickfont": {"size": 11}},
            "yaxis": {
                "gridcolor": "#f1f5f9",
                "zerolinecolor": "#e2e8f0",
                "rangemode": "tozero",
                "tickfont": {"size": 11},
            },
            "hovermode": "x unified",
            "hoverlabel": {"bgcolor": "#0f172a", "font": {"color": "#ffffff"}},
            "annotations": [] if has_data else [{
                "text": empty_message,
                "xref": "paper",
                "yref": "paper",
                "x": 0.5,
                "y": 0.5,
                "showarrow": False,
                "font": {"size": 13, "color": "#94a3b8"},
            }],
        }

        return {"data": [trace], "layout": layout}

    def create_layout(self):
        summary = Comment.summary()
        return html.Div(
            className="container",
            children=[
                dcc.Store(id="table-words-data"),
                dcc.Store(id="table-render-ack"),
                dcc.Store(id="selected-word-store"),
                html.Button(
                    id="timeline-trigger-btn",
                    type="button",
                    n_clicks=0,
                    tabIndex="-1",
                    **{"aria-hidden": "true"},
                    style={
                        "position": "absolute",
                        "width": "1px",
                        "height": "1px",
                        "overflow": "hidden",
                        "opacity": 0,
                        "pointerEvents": "none",
                        "margin": 0,
                        "padding": 0,
                        "border": 0,
                    },
                ),
                html.Div(
                    className="title hero-header",
                    children=[
                        html.Div(
                            className="hero-copy",
                            children=[
                                html.Span("Wordalyzer Dashboard", className="hero-eyebrow"),
                                html.H1(children="Statistics & Timelines"),
                                html.P(
                                    children=f"Dataset: {self.data_name} — Word and hashtag frequency, sentiment summary, and usage timelines."
                                ),
                            ],
                        ),
                        html.Div(
                            className="score-average",
                            children=[
                                html.Span("Weighted Score Average", className="score-average-label"),
                                html.Span(f"{summary['weighted_score']:.4f}", className="score-average-value"),
                            ],
                        ),
                    ],
                ),
                html.Div(
                    className="stats-grid",
                    children=[
                        html.Div(className="stat-card stat-card--blue", children=[
                            html.Div("Comments", className="stat-label"),
                            html.Div(f"{summary['total_comments']:,}", className="stat-value"),
                            html.Div(f"{summary['unique_authors']:,} unique authors", className="stat-sub"),
                        ]),
                        html.Div(className="stat-card stat-card--rose", children=[
                            html.Div("Total Likes", className="stat-label"),
                            html.Div(f"{summary['total_likes']:,}", className="stat-value"),
                            html.Div(f"{summary['avg_likes']:.1f} avg / comment", className="stat-sub"),
                        ]),
                        html.Div(className="stat-card stat-card--emerald", children=[
                            html.Div("Sentiment Breakdown", className="stat-label"),
                            html.Div(
                                f"+{summary['positive_count']} / {summary['neutral_count']} / -{summary['negative_count']}",
                                className="stat-value",
                            ),
                            html.Div(f"unweighted avg {summary['unweighted_score']:.4f}", className="stat-sub"),
                        ]),
                        html.Div(
                            id="marker-stats-card",
                            className="stat-card stat-card--indigo",
                            children=self._build_marker_stats_children(self.marker),
                        ),
                    ],
                ),
                html.Div(
                    className="panel controls-panel",
                    children=[
                        html.Div(
                            className="controls-row",
                            children=[
                                html.Div(
                                    className="control-group",
                                    children=[
                                        html.Div(children="Chart Limit", className="control-label"),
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
                    ],
                ),
                html.Div(
                    className="panel chart-panel",
                    children=[
                        html.Div(
                            className="panel-header",
                            children=[
                                html.Div([
                                    html.H2("Top Words Distribution", className="panel-title"),
                                    html.P("Most frequent tokens for the active marker and limit", className="panel-subtitle"),
                                ]),
                            ],
                        ),
                        dcc.Graph(
                            id="words-chart",
                            figure=self._build_words_figure(self.x, self.y),
                            config={"displaylogo": False, "responsive": True},
                            style={"height": "380px"},
                        ),
                    ],
                ),
                html.Div(
                    id="workspace-grid",
                    className="workspace-grid",
                    children=[
                        html.Div(
                            id="table-panel",
                            className="panel table-panel",
                            children=[
                                html.Div(
                                    className="panel-header table-panel-header",
                                    children=[
                                        html.Div(
                                            className="table-heading-group",
                                            children=[
                                                html.H2("Frequency Table", className="panel-title"),
                                                html.Span("0 words", id="table-word-count-badge", className="count-badge"),
                                            ],
                                        ),
                                        html.Div(
                                            className="panel-actions",
                                            children=[
                                                html.Button(
                                                    id="btnSaveTable",
                                                    type="button",
                                                    className="download-button",
                                                    title="Export table",
                                                    children=[
                                                        html.I(className="fas fa-download"),
                                                        html.Span("Export"),
                                                    ],
                                                ),
                                                html.Button(
                                                    id="btnToggleTableWidth",
                                                    type="button",
                                                    className="expand-button",
                                                    title="Enlarge frequency table",
                                                    **{"aria-expanded": "false"},
                                                    children=[
                                                        html.I(className="fas fa-expand-alt"),
                                                        html.Span("Expand", className="expand-button-label"),
                                                    ],
                                                ),
                                            ],
                                        ),
                                    ],
                                ),
                                html.Div(
                                    className="table-scroll-container",
                                    children=[
                                        html.Table(
                                            id="tableWords",
                                            className="table-words",
                                            children=[
                                                html.Thead(
                                                    html.Tr(children=[
                                                        html.Th("Word"),
                                                        html.Th("Iterations"),
                                                        html.Th("Word"),
                                                        html.Th("Iterations"),
                                                    ]),
                                                ),
                                                html.Tbody(id="tableWordsBody"),
                                            ],
                                        ),
                                    ],
                                ),
                            ],
                        ),
                        html.Div(
                            id="timeline-panel",
                            className="panel timeline-panel",
                            children=[
                                html.Div(
                                    className="panel-header timeline-panel-header",
                                    children=[
                                        html.Div([
                                            html.H2("Word Timeline", className="panel-title"),
                                            html.P("Click any word in the table to inspect usage over time", className="panel-subtitle"),
                                        ]),
                                        html.Button(
                                            id="btnToggleTimelineWidth",
                                            type="button",
                                            className="expand-button",
                                            title="Enlarge timeline chart",
                                            **{"aria-expanded": "false"},
                                            children=[
                                                html.I(className="fas fa-expand-alt"),
                                                html.Span("Expand", className="expand-button-label"),
                                            ],
                                        ),
                                    ],
                                ),
                                dcc.Graph(
                                    id="timeline-chart",
                                    figure=self._build_timeline_figure(),
                                    config={"displaylogo": False, "responsive": True},
                                    style={"height": "420px"},
                                ),
                            ],
                        ),
                    ],
                ),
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
                                            **{"aria-expanded": "false"},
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
                                    id="export-quality-panel",
                                    className="export-quality-panel",
                                    **{"aria-hidden": "true"},
                                    children=[
                                        html.Div("PNG Image Quality", className="export-quality-title"),
                                        html.Div(
                                            className="export-quality-grid",
                                            children=[
                                                html.Button(
                                                    id="btnExportPngStandard",
                                                    type="button",
                                                    className="export-quality-option",
                                                    children=[
                                                        html.Span("Standard Quality", className="export-quality-name"),
                                                        html.Span("Balanced resolution · smaller file", className="export-quality-desc"),
                                                    ],
                                                ),
                                                html.Button(
                                                    id="btnExportPngHigh",
                                                    type="button",
                                                    className="export-quality-option export-quality-high",
                                                    children=[
                                                        html.Span("High Quality", className="export-quality-name"),
                                                        html.Span("Up to 4x detail · sharper on zoom", className="export-quality-desc"),
                                                    ],
                                                ),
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
            return self._build_words_figure(self.x, self.y),

    def handle_marker_change_event(self):
        @self.dashboard.callback(
            [Output("table-words-data", "data"), Output("marker-stats-card", "children")],
            [Input("marker-char", "value")],
        )
        def update_table_words_by_marker_change(marker):
            active_marker = _normalize_marker(marker)
            tx, ty = self.extract_dataset(0, active_marker)
            self.marker = active_marker
            self.table_marker = active_marker
            self.tx, self.ty = tx, ty
            payload = {
                "dataset": self.data_name,
                "marker": active_marker,
                "items": [[word, count] for word, count in zip(tx, ty)],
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
                return self._build_timeline_figure(
                    list(dataset.keys()),
                    list(dataset.values()),
                    f"Timeline for '{word}'",
                    f"No dated occurrences found for '{word}'",
                ),

            return self._build_timeline_figure(),

    def handle_excel_export_route(self):
        @self.dashboard.server.route("/export/excel")
        def export_table_as_excel():
            if "marker" in request.args:
                requested_marker = _normalize_marker(request.args.get("marker"))
            else:
                requested_marker = self.table_marker

            if requested_marker == self.table_marker and self.tx is not None:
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
