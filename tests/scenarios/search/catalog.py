"""Return matching labels, preserving the input order and spelling."""


def search(labels, query):
    if not query:
        return list(labels)
    return [label for label in labels if query in label]
