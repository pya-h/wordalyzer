def find_max(collection):
    if not collection:
        return (None, None)
    max_idx = list(collection.keys())[0] if type(collection) is dict else 0
    max_value = collection[max_idx]
    for key in collection:
        if collection[key] > collection[max_idx]:
            max_idx = key
            max_value = collection[key]

    return (max_idx, max_value)


def sort_by_y(x, y):
    if len(x) != len(y):
        raise Exception("x and y must be correlated and from the same length")
    if not x:
        return [], []
    pairs = sorted(zip(x, y), key=lambda pair: pair[1], reverse=True)
    sorted_x, sorted_y = zip(*pairs)
    return list(sorted_x), list(sorted_y)


def sort_dict(statistics):
    return dict(sorted(statistics.items(), key=lambda kv: (kv[1], kv[0]), reverse=True))


def date_sort(lst):
    return sorted(lst, key=lambda item: item.date)
