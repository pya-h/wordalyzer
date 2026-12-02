from contextlib import closing
import re
import sqlite3
from .word import Word, Comment

(DEFAULT_DATABASE_FILENAME, TABLE_COMMENTS, TABLE_POSTS, COL_TEXT, COL_ID, COL_POST_ID, COL_OWNER, COL_DATE, COL_LIKES,
 COL_LOCATION, COL_SCORE) \
    = ('models/database.db', 'comment', 'post', 'text', 'id', 'post_id', 'owner', 'date', 'likes', 'location', 'score')


def dict_factory(cursor, row):
    dict_result = {}
    for index, column in enumerate(cursor.description):
        dict_result[column[0]] = row[index]
    return dict_result


def db_load(database=DEFAULT_DATABASE_FILENAME, table_name=TABLE_COMMENTS, queries=None):
    # sqlite3 connection context only commits/rolls back and leaves the file handle open
    with closing(sqlite3.connect(database)) as connection:
        connection.row_factory = dict_factory
        cursor = connection.cursor()
        return list(cursor.execute(f"SELECT * FROM {table_name}"))


def extract_words(database):
    Comment.S = []
    Word.S = []
    for row in database:
        _id = row[COL_ID]
        text = row[COL_TEXT] or ""
        post_id = row[COL_POST_ID]
        owner = row[COL_OWNER]
        date = row[COL_DATE]
        likes = row[COL_LIKES]
        score = row[COL_SCORE]
        Comment(text, post_id, owner, likes, score, date)
        words = re.split(r"[\s+,.;:'\"/!_]", text)
        words = filter(lambda s: s, words)
        for word in words:
            Word(_id, post_id, word, owner, date, likes, score)
