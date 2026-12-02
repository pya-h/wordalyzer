from shared import sort_dict, date_sort


class Comment:
    S = []

    def __init__(self, text, post_id, owner, likes, score, date) -> None:
        self._ = text
        self.likes = likes
        self.score = score
        self.owner = owner
        self.date = date
        self.post_id = post_id
        Comment.S.append(self)

    @staticmethod
    def average():
        if not Comment.S:
            return 0.0
        _sum = 0.0
        sum_likes = 0
        for comment in Comment.S:
            likes = comment.likes or 0
            score = comment.score or 0.0
            sum_likes += likes
            _sum += score * likes
        if sum_likes == 0:
            return sum(c.score or 0.0 for c in Comment.S) / len(Comment.S)
        return _sum / sum_likes

    @staticmethod
    def summary():
        total_comments = len(Comment.S)
        if total_comments == 0:
            return {
                "total_comments": 0,
                "unique_authors": 0,
                "total_likes": 0,
                "avg_likes": 0.0,
                "weighted_score": 0.0,
                "unweighted_score": 0.0,
                "positive_count": 0,
                "negative_count": 0,
                "neutral_count": 0,
                "date_range": (None, None),
            }

        total_likes = sum(c.likes or 0 for c in Comment.S)
        scores = [c.score or 0.0 for c in Comment.S]
        dates = [c.date for c in Comment.S if c.date]
        return {
            "total_comments": total_comments,
            "unique_authors": len({c.owner for c in Comment.S if c.owner is not None}),
            "total_likes": total_likes,
            "avg_likes": total_likes / total_comments,
            "weighted_score": Comment.average(),
            "unweighted_score": sum(scores) / total_comments,
            "positive_count": sum(1 for s in scores if s > 0),
            "negative_count": sum(1 for s in scores if s < 0),
            "neutral_count": sum(1 for s in scores if s == 0),
            "date_range": (min(dates), max(dates)) if dates else (None, None),
        }


class Word:
    S = []

    def __init__(self, _id, post_id, word, owner, date, likes=0, score=0.0):
        self.id = _id
        self.post_id = post_id
        self._ = word.lower()
        self.owner = owner
        self.date = date
        Word.S.append(self)

    @staticmethod
    def iterations(marker=None, date=None, owner=None, post_id=None):
        iters = {}
        active_marker = marker if marker and marker.lower() != 'none' else None
        for word in Word.S:
            if date and word.date != date:
                continue
            if owner and word.owner != owner:
                continue
            if post_id and word.post_id != post_id:
                continue

            if not active_marker:
                actual_word = word._
            elif len(word._) > 1 and word._[0] == active_marker:
                actual_word = word._[1:]
            else:
                continue
            iters[actual_word] = iters.get(actual_word, 0) + 1

        return sort_dict(iters)

    @staticmethod
    def most_used(limit=None, marker=None):
        word_stats = Word.iterations(marker)
        if not limit or limit <= 0 or limit >= len(word_stats):
            return word_stats
        items = list(word_stats.items())[:limit]
        return [word for word, _ in items], [count for _, count in items]

    def __str__(self) -> str:
        return self._

    @staticmethod
    def timeline(word, marker=None):
        prefix = marker if marker and marker.lower() != 'none' else ""
        target = f"{prefix}{word}".lower()
        sames = date_sort([w for w in Word.S if w._.lower() == target and w.date])
        tl = {}
        for sw in sames:
            tl[sw.date] = tl.get(sw.date, 0) + 1
        return tl

    @staticmethod
    def summary(marker=None):
        word_stats = Word.iterations(marker)
        if not word_stats:
            return {
                "total_tokens": 0,
                "unique_words": 0,
                "top_word": (None, 0),
            }
        first_word = next(iter(word_stats))
        return {
            "total_tokens": sum(word_stats.values()),
            "unique_words": len(word_stats),
            "top_word": (first_word, word_stats[first_word]),
        }
