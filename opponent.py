from random import choice
from time import monotonic

from game import MILLS, NEIGHBORS, advance, legal_moves, position_key, winner

DIFFICULTIES = {
    "쉬움": (0, 0),
    "보통": (1, 0.12),
    "어려움": (3, 0.45),
    "매우 어려움": (6, 1.4),
}


def evaluate(state, player):
    opponent = 3 - player
    board = state.board
    score = 110 * (
        board.count(player) + state.stock[player - 1]
        - board.count(opponent) - state.stock[opponent - 1]
    )

    for mill in MILLS:
        values = tuple(board[index] for index in mill)
        if opponent not in values:
            score += (0, 2, 19, 28)[values.count(player)]
        if player not in values:
            score -= (0, 2, 19, 28)[values.count(opponent)]

    for index, owner in enumerate(board):
        if owner:
            openings = sum(board[target] == 0 for target in NEIGHBORS[index])
            score += openings * (2 if owner == player else -2)

    return score


def choose_move(state, difficulty, history=None):
    moves = legal_moves(state)
    if not moves:
        return None

    depth_limit, seconds = DIFFICULTIES[difficulty]
    if depth_limit == 0:
        return choice(moves)

    player = state.player
    deadline = monotonic() + seconds
    repetitions = dict(history or {position_key(state): 1})

    def ordered_children(position, options, preferred=None):
        children = [(move, advance(position, move)) for move in options]
        return sorted(
            children,
            key=lambda pair: (pair[0] == preferred, evaluate(pair[1], position.player)),
            reverse=True,
        )

    def search(position, depth, alpha, beta):
        if monotonic() >= deadline:
            raise TimeoutError

        victor = winner(position)
        if victor:
            return (100_000 + depth) * (1 if victor == player else -1)

        key = position_key(position)
        previous_count = repetitions.get(key, 0)
        if previous_count >= 2 or position.quiet_turns >= 100:
            return 0
        if depth == 0:
            return evaluate(position, player)

        repetitions[key] = previous_count + 1
        maximizing = position.player == player
        score = -float("inf") if maximizing else float("inf")

        try:
            for _, child in ordered_children(position, legal_moves(position)):
                value = search(child, depth - 1, alpha, beta)
                if maximizing:
                    score = max(score, value)
                    alpha = max(alpha, score)
                else:
                    score = min(score, value)
                    beta = min(beta, score)
                if alpha >= beta:
                    break
            return score
        finally:
            if previous_count:
                repetitions[key] = previous_count
            else:
                del repetitions[key]

    best = moves[0]
    try:
        for depth in range(1, depth_limit + 1):
            best_score = -float("inf")
            preferred = best if depth > 1 else None
            for move, child in ordered_children(state, moves, preferred):
                score = search(child, depth - 1, best_score, float("inf"))
                if score > best_score:
                    best_score, candidate = score, move
            best = candidate
    except TimeoutError:
        pass

    return best