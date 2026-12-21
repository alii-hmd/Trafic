"""Minimal PPO (clipped) actor-critic for traffic signal control.

Requires PyTorch. This is a synchronous PPO suitable for short experiments.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import numpy as np


def _require_torch():
    try:
        import torch
        import torch.nn as nn
        import torch.optim as optim
    except ImportError as exc:
        raise RuntimeError(
            "PyTorch is required for PPO. Install it with: pip install -r requirements-train.txt"
        ) from exc
    return torch, nn, optim


@dataclass
class PPOConfig:
    state_dim: int = 4
    hidden_dim: int = 32
    gamma: float = 0.99
    lr: float = 3e-4
    clip_eps: float = 0.2
    epochs: int = 4
    seed: int = 42


class PPOAgent:
    def __init__(self, config: PPOConfig) -> None:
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
        torch.manual_seed(config.seed)
        np.random.seed(config.seed)

    def select_action(self, state: np.ndarray):
        state_t = self.torch.tensor(state, dtype=self.torch.float32).unsqueeze(0)
        probs = self.actor(state_t)
        dist = self.torch.distributions.Categorical(probs)
        action = dist.sample()
        value = self.critic(state_t)
        logp = dist.log_prob(action)
        return int(action.item()), logp.detach(), value.squeeze(0).detach()

    def evaluate_actions(self, states_t, actions_t):
        probs = self.actor(states_t)
        dist = self.torch.distributions.Categorical(probs)
        logp = dist.log_prob(actions_t)
        entropy = dist.entropy().mean()
        values = self.critic(states_t).squeeze(-1)
        return logp, entropy, values

    def update(self, states, actions, old_logps, returns, advantages) -> float:
        torch = self.torch
        states_t = torch.tensor(np.array(states), dtype=torch.float32)
        actions_t = torch.tensor(actions, dtype=torch.long)
        old_logps_t = torch.stack(old_logps).detach()
        returns_t = torch.tensor(np.array(returns), dtype=torch.float32)
        advantages_t = torch.tensor(np.array(advantages), dtype=torch.float32)
        if advantages_t.std() > 1e-8:
            advantages_t = (advantages_t - advantages_t.mean()) / (advantages_t.std() + 1e-8)

        last_loss = 0.0
        for _ in range(self.config.epochs):
            logp, entropy, values = self.evaluate_actions(states_t, actions_t)
            ratio = (logp - old_logps_t).exp()
            surr1 = ratio * advantages_t
            surr2 = torch.clamp(ratio, 1.0 - self.config.clip_eps, 1.0 + self.config.clip_eps) * advantages_t
            actor_loss = -torch.min(surr1, surr2).mean()
            critic_loss = (returns_t - values).pow(2).mean()
            loss = actor_loss + 0.5 * critic_loss - 0.01 * entropy
            self.optimizer.zero_grad()
            loss.backward()
            self.optimizer.step()
            last_loss = float(loss.detach())
        return last_loss
