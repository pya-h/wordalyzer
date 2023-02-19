import os
import dash
from dash import dcc, html, no_update, callback_context
from dash.dependencies import ALL, Input, Output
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
        self.dashboard.layout = self.create_layout()
        self.data_name = os.path.splitext(data_name)[0] or "dataset"
        self.handle_preference_change_event()
        self.handle_marker_change_event()
        self.handle_timeline_word_select_event()
        self.handle_save_table_event()

    def extract_dataset(self, limit, marker=None):
        self.dataset = Word.most_used(limit=int(limit), marker=_normalize_marker(marker))
        if type(self.dataset) is dict:
            return list(self.dataset.keys()), list(self.dataset.values())
        return self.dataset

    def create_layout(self):
        return html.Div(
            className="container",
            children=[
                html.Div(
                    className="title",
                    children=[
                        html.H1(children="Statistics & Timelines"),
                        html.P(
                            children="Here we count all the hashtags that are used among the comments of post viewers:"),
                    ]
                ),
                html.Hr(className="separator"),
                html.Div(
                    children=[
                        html.Div(children="Limit", className="preference-drop-down"),
                        dcc.Dropdown(
                            id="limit-filter",
                            options=[5, 10, 15, 20, 25, 30, 35, 40, 45, 50],
                            value=10,
                            clearable=False,
                            className="preference-drop-down"
                        ),
                        html.Div(children="Marker Character", className="preference-drop-down"),
                        dcc.Dropdown(
                            id="marker-char",
                            options=['None', '#', '$', '!', '@', '%', '^', '&', '*', '(', '_', '-', '~', '.'],
                            value='#',
                            clearable=False,
                            className="preference-drop-down"
                        ),
                    ]
                ),
                dcc.Graph(id="words-chart"),
                html.Hr(className="separator"),
                html.H1(className="score-average", children=f"Score average is {Comment.average()}"),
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
            [Output("tableWordsBody", "children")],
            [Input("marker-char", "value")],
        )
        def update_table_words_by_marker_change(marker):
            return [self.update_table_words(marker)]

    def handle_timeline_word_select_event(self):
        @self.dashboard.callback(
            [Output("timeline-chart", "figure")],
            [Input({"type": "word-btn", "index": ALL}, "n_clicks")],
        )
        def change_word_timeline(clicks):
            triggered_id = callback_context.triggered_id
            triggered = callback_context.triggered
            if (
                isinstance(triggered_id, dict)
                and triggered
                and triggered[0].get("value")
            ):
                idx = triggered_id.get("index")
                if isinstance(idx, int) and 0 <= idx < len(self.tx):
                    word = self.tx[idx]
                    dataset = Word.timeline(word, self.marker)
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

    def update_table_words(self, marker=None):
        active_marker = self.marker if marker is None else _normalize_marker(marker)
        self.marker = active_marker
        tbody = []
        self.tx, self.ty = self.extract_dataset(0, active_marker)

        for i in range(0, len(self.tx), 2):
            row_cells = [
                html.Td(),
                html.Td(html.Button(self.tx[i], id={"type": "word-btn", "index": i},
                                    n_clicks=0, className="word-button")),
                html.Td(self.ty[i]),
            ]
            if i + 1 < len(self.tx):
                row_cells.extend([
                    html.Td(html.Button(self.tx[i + 1], id={"type": "word-btn", "index": i + 1},
                                        n_clicks=0, className="word-button")),
                    html.Td(self.ty[i + 1]),
                ])
            else:
                row_cells.extend([html.Td(), html.Td()])
            tbody.append(html.Tr(children=row_cells))
        return tbody
