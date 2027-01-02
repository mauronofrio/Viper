"""tokenizers.trainers: Viper's version of tokenizers does not train."""
from ._args import publish


def missing():
    raise NotImplementedError("Viper's version of tokenizers does not train: make the tokenizer with Python, save it and load its tokenizer.json")


class Trainer:
    def __init__(self, *args, **kwargs):
        missing()


class BpeTrainer(Trainer):
    pass


class WordPieceTrainer(Trainer):
    pass


class WordLevelTrainer(Trainer):
    pass


class UnigramTrainer(Trainer):
    pass


class ParityBpeTrainer:
    def __init__(self, *args, **kwargs):
        missing()


publish([Trainer, BpeTrainer, WordPieceTrainer, WordLevelTrainer, UnigramTrainer, ParityBpeTrainer], "tokenizers.trainers")
