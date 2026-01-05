import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

class OptionsTradingEnv:
    """
    Simulated Environment for Options Trading.
    State: Market Data (Price, IV, Greeks), Portfolio State
    Action: [Hold, Sell Put, Buy Back Put, Sell Call, Buy Back Call]
    Reward: Profit/Loss + Risk Adjustment
    """
    def __init__(self):
        self.state_dim = 10 # Example: Price, Delta, Gamma, Vega, Theta, Cash, StockPos, OptPos, IV, Time
        self.action_dim = 5
        self.current_step = 0

    def reset(self):
        self.current_step = 0
        return np.zeros(self.state_dim)

    def step(self, action):
        self.current_step += 1
        next_state = np.random.randn(self.state_dim) # Mock transition
        reward = 1.0 # Mock reward
        done = self.current_step > 100
        return next_state, reward, done, {}

# --- Advanced Architecture Components (Conceptual) ---

class SparseAttention(nn.Module):
    """
    Sparse Attention module implementing Local Window Attention.

    This implementation uses a sliding window mask to limit attention to local context.
    Note: Actual computational savings depend on the `scaled_dot_product_attention` backend implementation.

    Args:
        embed_dim (int): Embedding dimension.
        num_heads (int): Number of attention heads.
        window_size (int): Size of the attention window (one-sided). Total window is 2*window_size + 1.
    """
    def __init__(self, embed_dim, num_heads, window_size=16):
        super(SparseAttention, self).__init__()
        self.embed_dim = embed_dim
        self.num_heads = num_heads
        self.window_size = window_size
        self.head_dim = embed_dim // num_heads

        assert self.head_dim * num_heads == self.embed_dim, "embed_dim must be divisible by num_heads"

        # Linear layers for Q, K, V projection
        self.qkv = nn.Linear(embed_dim, embed_dim * 3)
        self.out_proj = nn.Linear(embed_dim, embed_dim)

        # Cache for the mask
        self.register_buffer("mask", None, persistent=False)

    def _get_mask(self, L, device):
        # Create a banded mask
        # If mask is cached and size matches, return it
        if self.mask is not None and self.mask.shape[0] == L and self.mask.shape[1] == L:
            return self.mask

        mask = torch.ones(L, L, device=device, dtype=torch.bool)
        # Keep diagonal and window_size off-diagonals
        mask = torch.triu(mask, diagonal=-self.window_size)
        mask = torch.tril(mask, diagonal=self.window_size)

        self.mask = mask
        return mask

    def forward(self, x):
        # Input x: (L, N, E) or (L, E) if unbatched

        is_batched = x.dim() == 3
        if not is_batched:
            x = x.unsqueeze(1) # (L, 1, E)

        L, N, E = x.shape

        # Compute Q, K, V
        qkv = self.qkv(x)
        q, k, v = qkv.chunk(3, dim=-1)

        # Reshape to (N, num_heads, L, head_dim)
        # Correct reshaping: (L, N, E) -> (L, N, H, D) -> (N, H, L, D)
        q = q.view(L, N, self.num_heads, self.head_dim).permute(1, 2, 0, 3)
        k = k.view(L, N, self.num_heads, self.head_dim).permute(1, 2, 0, 3)
        v = v.view(L, N, self.num_heads, self.head_dim).permute(1, 2, 0, 3)

        # Get mask
        attn_mask = self._get_mask(L, x.device)

        # Apply Scaled Dot Product Attention
        # attn_mask shape (L, L) broadcasts to (N, num_heads, L, L)
        output = F.scaled_dot_product_attention(q, k, v, attn_mask=attn_mask)

        # Reshape back to (L, N, E)
        # Output: (N, num_heads, L, head_dim) -> (L, N, num_heads, head_dim) -> (L, N, E)
        output = output.permute(2, 0, 1, 3).contiguous().view(L, N, E)

        output = self.out_proj(output)

        if not is_batched:
            output = output.squeeze(1)

        return output

class NeuralMemory(nn.Module):
    """
    Neural Memory mechanism for Continual Learning.
    """
    def __init__(self, memory_size, memory_dim):
        super(NeuralMemory, self).__init__()
        self.memory = nn.Parameter(torch.randn(memory_size, memory_dim))

    def read(self, query):
        # Simple dot product attention read
        scores = torch.matmul(query, self.memory.T)
        weights = F.softmax(scores, dim=-1)
        read_out = torch.matmul(weights, self.memory)
        return read_out

    def write(self, input_data):
        # Update memory (simplified)
        pass

class Agent(nn.Module):
    """
    RL Agent with requested advanced features.
    """
    def __init__(self, state_dim, action_dim):
        super(Agent, self).__init__()
        self.fc1 = nn.Linear(state_dim, 128)
        self.attention = SparseAttention(128, 4)
        self.memory = NeuralMemory(100, 128)
        self.fc_policy = nn.Linear(128, action_dim)
        self.fc_value = nn.Linear(128, 1)

    def forward(self, x):
        x = F.relu(self.fc1(x))
        # Add batch dimension for attention if needed, or reshape
        x = x.unsqueeze(0)
        x = self.attention(x)
        x = x.squeeze(0)

        # Memory interaction
        mem_read = self.memory.read(x)
        x = x + mem_read # Residual connection

        policy_logits = self.fc_policy(x)
        value = self.fc_value(x)
        return policy_logits, value

    def act(self, state):
        state_t = torch.FloatTensor(state)
        logits, _ = self.forward(state_t)
        probs = F.softmax(logits, dim=-1)
        action = torch.argmax(probs).item()
        return action
