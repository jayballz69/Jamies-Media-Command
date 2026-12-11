"""Guard against effectively repeated lineups, independent of generated names."""


def repeated_lineup(left, right):
    if left.get('media_type') != right.get('media_type'):
        return False
    a={str(i['id']) for i in left.get('items', []) if i.get('id') is not None}
    b={str(i['id']) for i in right.get('items', []) if i.get('id') is not None}
    if not a or not b:
        return False
    common=len(a & b)
    # Require both near containment and similarly sized shelves. A focused
    # micro-collection inside a large genre library is not a duplicate.
    return common/min(len(a),len(b)) >= .85 and common/len(a | b) >= .60
