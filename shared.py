def find_max(collection):
    if not collection:
        return (None, None)
    items = iter(collection.items()) if isinstance(collection, dict) else enumerate(collection)
    max_key, max_value = next(items)
    for key, value in items:
        if value > max_value:
            max_key = key
            max_value = value

    return (max_key, max_value)


def sort_by_y(x, y):
    if len(x) != len(y):
        raise Exception("x and y must be correlated and from the same length")
    if not x:
        return [], []
    pairs = sorted(zip(x, y), key=lambda pair: (pair[1], pair[0]), reverse=True)
    sorted_x, sorted_y = zip(*pairs)
    return list(sorted_x), list(sorted_y)


def sort_dict(statistics):
    return dict(sorted(statistics.items(), key=lambda kv: (kv[1], kv[0]), reverse=True))


def date_sort(lst):
    return sorted(lst, key=lambda item: item.date or "")
