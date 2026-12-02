import os
import dash
from dash import dcc, html, no_update
from dash.dependencies import Input, Output
import pandas as pd
from termcolor import cprint
from models.word import Word, Comment
from shared import sort_by_y


def _normalize_marker(marker):
    return marker if marker and marker.lower() != 'none' else None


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
        self.handle_save_table_event()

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
                            html.Button(id="btnSaveTable", className="download-button",
                                        children=html.I(className="fas fa-cloud-upload-alt"))
                        ), html.Th("Word"), html.Th("Iterations"), html.Th("Word"), html.Th("Iterations"), ]),
                    ),
                    html.Tbody(id="tableWordsBody")
                ]),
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

    def handle_save_table_event(self):
        @self.dashboard.callback(
            Output("btnSaveTable", "n_clicks"),
            [Input("btnSaveTable", "n_clicks")]
        )
        def save_table_as_excel(click):
            if not click or not self.tx:
                return no_update
            data_frame = pd.DataFrame({"Word": self.tx, "Iterations": self.ty})
            if not os.path.exists('excels'):
                os.makedirs('excels')

            output_path = f"excels/{self.data_name}.xlsx"
            data_frame.to_excel(output_path, index=False)
            cprint(f"Successfully exported to excel as '{output_path}'", "green")
            return no_update

    def run(self, port=8000, debug=False):
        self.dashboard.run_server("127.0.0.1", port, debug=debug)
