"""Standalone X1 CTCNet (109,629 params), no external data paths."""
import torch
import torch.nn as nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence

VOCAB_SIZE = 29


class CTCNet(nn.Module):
    def __init__(self, c1=64, c2=96, h=64, s1=2, s2=1, vocab=VOCAB_SIZE):
        super().__init__()
        self.c1, self.c2, self.h, self.s1, self.s2 = c1, c2, h, s1, s2
        self.conv1 = nn.Conv1d(40, c1, 5, stride=s1, padding=2)
        self.conv2 = nn.Conv1d(c1, c2, 5, stride=s2, padding=2)
        self.gru = nn.GRU(c2, h, batch_first=True, bidirectional=True)
        self.fc = nn.Linear(2 * h, vocab)

    def conv_len(self, n):
        n = (n + self.s1 - 1) // self.s1 if self.s1 > 1 else n
        n = (n + self.s2 - 1) // self.s2 if self.s2 > 1 else n
        return n

    def forward(self, x, lengths=None):
        y = torch.relu(self.conv1(x))
        if lengths is not None:
            m = torch.ones(y.shape[0], 1, y.shape[2], device=y.device, dtype=y.dtype)
            for i, n in enumerate(lengths):
                l1 = (int(n) + self.s1 - 1) // self.s1 if self.s1 > 1 else int(n)
                if l1 < y.shape[2]:
                    m[i, :, l1:] = 0
            y = y * m
        y = torch.relu(self.conv2(y))
        if lengths is not None:
            m = torch.ones(y.shape[0], 1, y.shape[2], device=y.device, dtype=y.dtype)
            for i, n in enumerate(lengths):
                l1 = (int(n) + self.s1 - 1) // self.s1 if self.s1 > 1 else int(n)
                l2 = (l1 + self.s2 - 1) // self.s2 if self.s2 > 1 else l1
                if l2 < y.shape[2]:
                    m[i, :, l2:] = 0
            y = y * m
        y = y.transpose(1, 2)
        if lengths is None:
            y, _ = self.gru(y)
        else:
            lens = [max(1, self.conv_len(int(n))) for n in lengths]
            packed = pack_padded_sequence(y, lens, batch_first=True, enforce_sorted=False)
            out, _ = self.gru(packed)
            y, _ = pad_packed_sequence(out, batch_first=True)
        return self.fc(y)

    def config(self):
        return {"arch": "ctcnet_packed", "c1": self.c1, "c2": self.c2, "h": self.h,
                "strides": [self.s1, self.s2], "vocab": VOCAB_SIZE,
                "params": sum(p.numel() for p in self.parameters())}
