from dataclasses import dataclass


@dataclass(frozen=True)
class RankingWeights:
    preference_relevance: float = 0.25
    budget_fit: float = 0.25
    delivery_eta: float = 0.20
    cuisine_match: float = 0.15
    rating: float = 0.10
    distance: float = 0.05


DEFAULT_WEIGHTS = RankingWeights()
