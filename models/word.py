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
        sames = date_sort([w for w in Word.S if w._.lower() == target])
        tl = {}
        for sw in sames:
            tl[sw.date] = tl.get(sw.date, 0) + 1
        return tl
