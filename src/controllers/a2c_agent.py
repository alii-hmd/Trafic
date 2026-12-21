"""Minimal A2C components for traffic signal control.

This module defines a small actor-critic network and helpers. It requires
PyTorch (install from requirements-train.txt). The controller logic that
integrates with SUMO lives in scripts/run_a2c.py for now.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

import numpy as np


@dataclass
class A2CConfig:
    state_dim: int = 4
    hidden_dim: int = 32
    gamma: float = 0.99
    lr: float = 3e-4
    seed: int = 42


def _require_torch():
    try:
        import torch
        import torch.nn as nn
        import torch.optim as optim
    except ImportError as exc:
        raise RuntimeError(
            "PyTorch is required for A2C. Install it with: pip install -r requirements-train.txt"
        ) from exc
    return torch, nn, optim


class ActorCritic:
    """Small MLP actor-critic for discrete actions (2 actions)."""

    def __init__(self, config: A2CConfig) -> None:
        torch, nn, optim = _require_torch()
        self.torch = torch
        self.config = config
        self.actor = nn.Sequential(
            nn.Linear(config.state_dim, config.hidden_dim),
            nn.Tanh(),
            nn.Linear(config.hidden_dim, 2),
            nn.Softmax(dim=-1),
        )
        self.critic = nn.Sequential(
            nn.Linear(config.state_dim, config.hidden_dim),
            nn.Tanh(),
            nn.Linear(config.hidden_dim, 1),
        )
        params = list(self.actor.parameters()) + list(self.critic.parameters())
        self.optimizer = optim.Adam(params, lr=config.lr)
        self._set_seed(config.seed)

    def _set_seed(self, seed: int) -> None:
        self.torch.manual_seed(seed)
        np.random.seed(seed)

    def select_action(self, state: np.ndarray) -> Tuple[int, object, object]:
        state_t = self.torch.tensor(state, dtype=self.torch.float32).unsqueeze(0)
        probs = self.actor(state_t)
        dist = self.torch.distributions.Categorical(probs)
        action = dist.sample()
        value = self.critic(state_t)
        return int(action.item()), dist.log_prob(action), value.squeeze(0)

    def compute_loss(
        self,
        log_probs: list,
        values: list,
        rewards: list,
        dones: list,
    ) -> object:
        torch = self.torch
        returns = []
        R = torch.tensor([0.0])
        for reward, done in zip(reversed(rewards), reversed(dones)):
            R = reward + self.config.gamma * R * (1.0 - float(done))
            returns.insert(0, R)
        returns_t = torch.stack(returns).detach()
        values_t = torch.stack(values).squeeze()
        log_probs_t = torch.stack(log_probs)

        advantage = returns_t - values_t
        actor_loss = -(log_probs_t * advantage.detach()).mean()
        critic_loss = advantage.pow(2).mean()
        return actor_loss + 0.5 * critic_loss
