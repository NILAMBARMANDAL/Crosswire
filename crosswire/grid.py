"""Bounded backtracking. Coordinates float until the final board is centred."""
from collections import defaultdict
from random import Random


def cells(r, c, vertical, size):
    return [(r + i * vertical, c + i * (1 - vertical)) for i in range(size)]


def fit(board, r, c, v, word):
    path = cells(r, c, v, len(word))
    if (r-v, c-1+v) in board or (r+v*len(word), c+(1-v)*len(word)) in board:
        return
    for (y, x), ch in zip(path, word):
        if (y, x) in board:
            if board[y, x] != (ch, 1-v):
                return
        elif (y+1-v, x+v) in board or (y-1+v, x-v) in board:
            return
    return path


def layouts(pool, seed, count=72):
    rng = Random(seed)
    index = defaultdict(list)
    for k, item in enumerate(pool):
        for i, ch in enumerate(item['answer']):
            index[ch].append((k, i))

    def grow(board, placed, used, stories, budget):
        if len(placed) == 8:
            return placed
        ys, xs = zip(*board)
        lo, hi, left, right = min(ys), max(ys), min(xs), max(xs)
        anchors = list(board.items())
        rng.shuffle(anchors)
        for (y, x), (letter, axis) in anchors:
            if axis == 2:
                continue
            opts = index[letter][:]
            rng.shuffle(opts)
            v = 1-axis
            for k, offset in opts:
                item = pool[k]
                word, url = item['answer'], item['source']['url']
                if word in used or stories.count(url) >= 2:
                    continue
                if url in stories and rng.random() < .8:
                    continue
                r, c = y-v*offset, x-axis*offset
                end = len(word)-1
                if max(hi,r+v*end)-min(lo,r)>8 or max(right,c+axis*end)-min(left,c)>8:
                    continue
                path = fit(board, r, c, v, word)
                if not path:
                    continue
                budget[0] -= 1
                nxt = board.copy()
                for pos, ch in zip(path, word):
                    nxt[pos] = ch, 2 if pos in board else v
                result = grow(nxt, placed+[(r,c,v,k)], used|{word}, stories+[url], budget)
                if result:
                    return result
                if budget[0] <= 0:
                    return

    found = 0
    for _ in range(count*4):
        k = rng.randrange(len(pool))
        first = pool[k]
        word = first['answer']
        board = {(0,i):(ch,0) for i,ch in enumerate(word)}
        result = grow(board, [(0,0,0,k)], {word}, [first['source']['url']], [45])
        if result:
            yield result
            found += 1
            if found == count:
                break


def render(pool, layout):
    ys, xs = zip(*(pos for r,c,v,k in layout for pos in cells(r,c,v,len(pool[k]['answer']))))
    dy, dx = (8-max(ys)-min(ys))//2, (8-max(xs)-min(xs))//2
    grid = [['#']*9 for _ in range(9)]
    words, numbers = [], {}
    for r,c,v,k in sorted(layout):
        item = pool[k]
        r, c = r+dy, c+dx
        for (y,x), ch in zip(cells(r,c,v,len(item['answer'])), item['answer']):
            grid[y][x] = ch
        number = numbers.setdefault((r,c), len(numbers)+1)
        words.append(dict(item, id=str(number)+'AD'[v], row=r+1, col=c+1,
                          direction=('across','down')[v]))
    return [''.join(row) for row in grid], words
