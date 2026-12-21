"""SAC (Soft Actor-Critic) scaffold for discrete traffic-signal control.

This is a small synchronous SAC-style implementation for 2 actions (keep/end
green), intended as a thesis scaffold. It uses entropy regularization (alpha)
and twin Q critics. It is not a published SAC-TSC reproduction.

Reference for SAC: Haarnoja et al., Soft Actor-Critic, ICML 2018 / arXiv:1801.01290.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _require_torch():
    try:
        import torch
        import torch.nn as nn
        import torch.optim as optim
    except ImportError as exc:
        raise RuntimeError(
            "PyTorch is required for SAC. Install it with: pip install -r requirements-train.txt"
        ) from exc
    return torch, nn, optim


@dataclass
class SACConfig:
    state_dim: int = 4
    hidden_dim: int = 64
    gamma: float = 0.99
    lr: float = 3e-4
    tau: float = 0.005
    alpha: float = 0.2
    batch_size: int = 64
    buffer_size: int = 20000
    seed: int = 42


class _Replay:
    def __init__(self, capacity: int) -> None:
        self.capacity = capacity
        self.data: list[tuple[np.ndarray, int, float, np.ndarray, float]] = []
        self.pos = 0

    def push(self, s, a, r, ns, d) -> None:
        item = (np.asarray(s, dtype=np.float32), int(a), float(r), np.asarray(ns, dtype=np.float32), float(d))
        if len(self.data) < self.capacity:
            self.data.append(item)
        else:
            self.data[self.pos] = item
        self.pos = (self.pos + 1) % self.capacity

    def sample(self, batch_size: int):
        idx = np.random.choice(len(self.data), size=batch_size, replace=False)
        s, a, r, ns, d = zip(*(self.data[i] for i in idx))
        return np.stack(s), np.array(a), np.array(r, dtype=np.float32), np.stack(ns), np.array(d, dtype=np.float32)

    def __len__(self) -> int:
        return len(self.data)


class SACAgent:
    def __init__(self, config: SACConfig) -> None:
        torch, nn, optim = _require_torch()
        self.torch = torch
        self.nn = nn
        self.config = config
        torch.manual_seed(config.seed)
        np.random.seed(config.seed)

        def mlp(out_dim: int):
            return nn.Sequential(
                nn.Linear(config.state_dim, config.hidden_dim), nn.ReLU(),
                nn.Linear(config.hidden_dim, config.hidden_dim), nn.ReLU(),
                nn.Linear(config.hidden_dim, out_dim),
            )

        self.actor = mlp(2)
        self.q1 = mlp(2)
        self.q2 = mlp(2)
        self.q1_t = mlp(2)
        self.q2_t = mlp(2)
        self.q1_t.load_state_dict(self.q1.state_dict())
        self.q2_t.load_state_dict(self.q2.state_dict())
        self.actor_opt = optim.Adam(self.actor.parameters(), lr=config.lr)
        self.q_opt = optim.Adam(list(self.q1.parameters()) + list(self.q2.parameters()), lr=config.lr)
        self.replay = _Replay(config.buffer_size)

    def _probs(self, states):
        logits = self.actor(states)
        return self.torch.softmax(logits, dim=-1), self.torch.log_softmax(logits, dim=-1)

    def select_action(self, state: np.ndarray, deterministic: bool = False) -> int:
        state_t = self.torch.tensor(np.asarray(state, dtype=np.float32)).unsqueeze(0)
        with self.torch.no_grad():
            probs, _ = self._probs(state_t)
            if deterministic:
                return int(self.torch.argmax(probs, dim=-1).item())
            return int(self.torch.distributions.Categorical(probs).sample().item())

    def push(self, s, a, r, ns, d) -> None:
        self.replay.push(s, a, r, ns, d)

    def update(self) -> float | None:
        torch = self.torch
        if len(self.replay) < self.config.batch_size:
            return None
        s, a, r, ns, d = self.replay.sample(self.config.batch_size)
        s = torch.tensor(s)
        a = torch.tensor(a, dtype=torch.long)
        r = torch.tensor(r)
        ns = torch.tensor(ns)
        d = torch.tensor(d)

        with torch.no_grad():
            next_probs, next_logp = self._probs(ns)
            next_q = torch.min(self.q1_t(ns), self.q2_t(ns))
            next_v = (next_probs * (next_q - self.config.alpha * next_logp)).sum(dim=-1)
            target = r + (1.0 - d) * self.config.gamma * next_v

        q1 = self.q1(s).gather(1, a.unsqueeze(1)).squeeze(1)
        q2 = self.q2(s).gather(1, a.unsqueeze(1)).squeeze(1)
        q_loss = ((q1 - target) ** 2).mean() + ((q2 - target) ** 2).mean()
        self.q_opt.zero_grad()
        q_loss.backward()
        self.q_opt.step()

        probs, logp = self._probs(s)
        q = torch.min(self.q1(s), self.q2(s))
        actor_loss = (probs * (self.config.alpha * logp - q)).sum(dim=-1).mean()
        self.actor_opt.zero_grad()
        actor_loss.backward()
        self.actor_opt.step()

        with torch.no_grad():
            for p, pt in zip(self.q1.parameters(), self.q1_t.parameters()):
                pt.data.mul_(1 - self.config.tau).add_(self.config.tau * p.data)
            for p, pt in zip(self.q2.parameters(), self.q2_t.parameters()):
                pt.data.mul_(1 - self.config.tau).add_(self.config.tau * p.data)
        return float((q_loss + actor_loss).detach())

    def save(self, path) -> None:
        self.torch.save({"actor": self.actor.state_dict(), "q1": self.q1.state_dict(), "q2": self.q2.state_dict()}, path)

    def load(self, path) -> None:
        ckpt = self.torch.load(path, map_location="cpu")
        self.actor.load_state_dict(ckpt["actor"])
        self.q1.load_state_dict(ckpt["q1"])
        self.q2.load_state_dict(ckpt["q2"])
