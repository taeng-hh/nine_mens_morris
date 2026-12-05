from dataclasses import dataclass, replace

POINTS = (
    (0, 0), (0, 3), (0, 6), (3, 6), (6, 6), (6, 3), (6, 0), (3, 0),
    (1, 1), (1, 3), (1, 5), (3, 5), (5, 5), (5, 3), (5, 1), (3, 1),
    (2, 2), (2, 3), (2, 4), (3, 4), (4, 4), (4, 3), (4, 2), (3, 2),
)

MILLS = tuple(
    tuple(ring + (start + offset) % 8 for offset in range(3))
    for ring in (0, 8, 16)
    for start in (0, 2, 4, 6)
) + tuple((mid, mid + 8, mid + 16) for mid in (1, 3, 5, 7))

EDGES = {
    (ring + point, ring + (point + 1) % 8)
    for ring in (0, 8, 16)
    for point in range(8)
} | {
    (mid + ring, mid + ring + 8)
    for mid in (1, 3, 5, 7)
    for ring in (0, 8)
}

NEIGHBORS = tuple(
    tuple(sorted(b if a == point else a for a, b in EDGES if point in (a, b)))
    for point in range(24)
)

MILLS_AT = tuple(tuple(mill for mill in MILLS if point in mill) for point in range(24))


@dataclass(frozen=True)
class State:
    board: tuple[int, ...] = (0,) * 24
    stock: tuple[int, int] = (9, 9)
    player: int = 1
    quiet_turns: int = 0


@dataclass(frozen=True)
class Move:
    target: int
    source: int | None = None
    capture: int | None = None


def forms_mill(board, point, player):
    return any(all(board[index] == player for index in mill) for mill in MILLS_AT[point])


def destinations(state):
    player = state.player
    empty = tuple(index for index, owner in enumerate(state.board) if owner == 0)

    if any(state.stock):
        if state.stock[player - 1]:
            yield from ((None, target) for target in empty)
        return

    count = state.board.count(player)
    if count < 3:
        return

    for source, owner in enumerate(state.board):
        if owner == player:
            targets = empty if count == 3 else NEIGHBORS[source]
            yield from ((source, target) for target in targets if state.board[target] == 0)


def moved_board(state, move):
    board = list(state.board)
    if move.source is not None:
        board[move.source] = 0
    board[move.target] = state.player
    return tuple(board)


def legal_moves(state):
    opponent = 3 - state.player
    opponents = [index for index, owner in enumerate(state.board) if owner == opponent]
    exposed = [index for index in opponents if not forms_mill(state.board, index, opponent)]
    moves = []

    for source, target in destinations(state):
        move = Move(target, source)
        if opponents and forms_mill(moved_board(state, move), target, state.player):
            moves.extend(replace(move, capture=index) for index in exposed or opponents)
        else:
            moves.append(move)

    return moves


def advance(state, move):
    """합법적인 수를 적용하고 상대에게 차례를 넘긴다."""
    board = list(moved_board(state, move))
    stock = list(state.stock)

    if move.source is None:
        stock[state.player - 1] -= 1
    if move.capture is not None:
        board[move.capture] = 0

    quiet_turns = (
        state.quiet_turns + 1
        if move.source is not None and move.capture is None
        else 0
    )
    return State(tuple(board), tuple(stock), 3 - state.player, quiet_turns)


def position_key(state):
    return state.board, state.stock, state.player


def winner(state):
    if not any(state.stock) and next(destinations(state), None) is None:
        return 3 - state.player
    return None