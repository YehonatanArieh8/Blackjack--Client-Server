import random

SUITS = ["Heart", "Diamond", "Club", "Spade"]

class Card:
    def __init__(self, rank, suit):
        self.rank = rank
        self.suit = suit

    def value(self):
        if self.rank >= 10:
            return 10
        if self.rank == 1:
            return 11
        return self.rank

    def __str__(self):
        names = {1: "A", 11: "J", 12: "Q", 13: "K"}
        rank = names.get(self.rank, str(self.rank))
        return f"{rank} of {SUITS[self.suit]}"


class Deck:
    def __init__(self):
        self.cards = [Card(r, s) for r in range(1, 14) for s in range(4)]
        random.shuffle(self.cards)

    def draw(self):
        return self.cards.pop()

class Hand:
    def __init__(self):
        self.cards = []
        self.sum = 0

    def add(self, card):
        self.cards.append(card)
        self.sum += card.value()
