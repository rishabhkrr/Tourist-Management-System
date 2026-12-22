from dataclasses import asdict, dataclass

@dataclass
class ModelConfig:
    vocab_size: int = 8192
    block_size: int = 512
    n_layer: int = 6
    n_head: int = 6
    n_kv_head: int = 2
    n_embd: int = 384
    dropout: float = 0.05
    rope_theta: float = 10000.0

    def to_dict(self):
        return asdict(self)

DEFAULT_CONFIG = ModelConfig()
