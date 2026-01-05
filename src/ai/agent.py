import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from src.math.black_scholes import black_scholes_price
from src.math.greeks import calculate_greeks

class OptionsTradingEnv:
    """
    Simulated Environment for Options Trading.
    State: Market Data (Price, IV, Greeks), Portfolio State
    Action: [Hold, Sell Put, Buy Back Put, Sell Call, Buy Back Call]
    Reward: Profit/Loss + Risk Adjustment
    """
    def __init__(self):
        # State: Price, Delta, Gamma, Vega, Theta, Cash, StockPos, OptPos, IV, Time
        self.state_dim = 10
        self.action_dim = 5
        self.current_step = 0

        # Simulation parameters
        self.dt = 1/252 # Daily steps for simulation
        self.r = 0.05   # Risk-free rate

        # Initial values (set in reset)
        self.S = 100.0
        self.sigma = 0.2
        self.T = 30/365
        self.cash = 10000.0
        self.stock_pos = 0
        self.opt_pos = 0
        self.option_type = None
        self.K = None

    def reset(self):
        self.current_step = 0

        # Initialize market state with some randomness for robust training
        self.S = np.random.uniform(90.0, 110.0)  # Spot price between 90 and 110
        self.sigma = np.random.uniform(0.1, 0.4) # Volatility between 10% and 40%
        days = np.random.randint(20, 45)         # 20 to 45 days to expiration
        self.T = days / 365.0

        # Initialize portfolio
        self.cash = 10000.0
        self.stock_pos = 0
        self.opt_pos = 0 # -1 for short, 1 for long
        self.option_type = None # 'call' or 'put'
        self.K = None # Strike price

        return self._get_obs()

    def _get_obs(self):
        # Calculate Greeks for the current option position or 0
        if self.K is not None:
             greeks = calculate_greeks(self.option_type, self.S, self.K, self.T, self.r, self.sigma)
             delta = greeks['delta']
             gamma = greeks['gamma']
             vega = greeks['vega']
             theta = greeks['theta']
        else:
             delta = 0.0
             gamma = 0.0
             vega = 0.0
             theta = 0.0

        obs = np.array([
            self.S,
            delta,
            gamma,
            vega,
            theta,
            self.cash,
            self.stock_pos,
            self.opt_pos,
            self.sigma,
            self.T
        ], dtype=np.float32)
        return obs

    def get_portfolio_value(self):
        val = self.cash + self.stock_pos * self.S
        if self.opt_pos != 0:
            price = black_scholes_price(self.option_type, self.S, self.K, self.T, self.r, self.sigma)
            val += self.opt_pos * price * 100
        return val

    def step(self, action):
        self.current_step += 1
        prev_value = self.get_portfolio_value()

        # 1. Update Market (GBM)
        # S_t+1 = S_t * exp((r - 0.5*sigma^2)*dt + sigma*sqrt(dt)*Z)
        Z = np.random.randn()
        drift = (self.r - 0.5 * self.sigma**2) * self.dt
        diffusion = self.sigma * np.sqrt(self.dt) * Z
        self.S = self.S * np.exp(drift + diffusion)
        self.T -= self.dt

        # 2. Handle Action
        # Actions: 0: Hold, 1: Sell Put, 2: Buy Back Put, 3: Sell Call, 4: Buy Back Call

        # Prevent opening new positions if expired or about to expire
        can_open = self.T > 0

        if action == 1: # Sell Put
            if self.opt_pos == 0 and can_open:
                self.option_type = 'put'
                self.K = self.S # ATM for simplicity
                price = black_scholes_price('put', self.S, self.K, self.T, self.r, self.sigma)
                self.opt_pos = -1
                self.cash += price * 100

        elif action == 2: # Buy Back Put
            if self.opt_pos == -1 and self.option_type == 'put':
                price = black_scholes_price('put', self.S, self.K, self.T, self.r, self.sigma)
                self.opt_pos = 0
                self.cash -= price * 100
                self.K = None
                self.option_type = None

        elif action == 3: # Sell Call
            # Allow selling call only if we have stock (Covered Call)
            if self.opt_pos == 0 and self.stock_pos >= 100 and can_open:
                self.option_type = 'call'
                self.K = self.S # ATM
                price = black_scholes_price('call', self.S, self.K, self.T, self.r, self.sigma)
                self.opt_pos = -1
                self.cash += price * 100

        elif action == 4: # Buy Back Call
            if self.opt_pos == -1 and self.option_type == 'call':
                price = black_scholes_price('call', self.S, self.K, self.T, self.r, self.sigma)
                self.opt_pos = 0
                self.cash -= price * 100
                self.K = None
                self.option_type = None

        # 3. Handle Expiration / Assignment
        done = False
        info = {}

        if self.T <= 0:
            done = True
            if self.opt_pos == -1:
                # Assignment logic
                if self.option_type == 'put':
                    if self.S < self.K: # In the money put
                        # Assigned: Buy stock at K
                        self.stock_pos += 100
                        self.cash -= self.K * 100
                        info['assigned'] = True
                    else:
                        info['assigned'] = False

                elif self.option_type == 'call':
                    if self.S > self.K: # In the money call
                        # Assigned: Sell stock at K
                        self.stock_pos -= 100
                        self.cash += self.K * 100
                        info['assigned'] = True
                    else:
                        info['assigned'] = False

            # Close option position
            self.opt_pos = 0
            self.K = None
            self.option_type = None

        current_value = self.get_portfolio_value()
        reward = current_value - prev_value

        # Bankruptcy check
        if current_value < 0:
            done = True
            reward -= 1000 # Penalty

        return self._get_obs(), reward, done, info

# --- Advanced Architecture Components (Conceptual) ---

class SparseAttention(nn.Module):
    """
    Conceptual implementation of Sparse Attention.
    """
    def __init__(self, embed_dim, num_heads):
        super(SparseAttention, self).__init__()
        self.mha = nn.MultiheadAttention(embed_dim, num_heads)

    def forward(self, x):
        # In a real sparse attention, we would mask out distant or irrelevant tokens.
        # Here we use standard MHA as a placeholder for the architecture.
        attn_output, _ = self.mha(x, x, x)
        return attn_output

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
