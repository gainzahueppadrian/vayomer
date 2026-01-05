import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from src.math.black_scholes import black_scholes_price

class OptionsTradingEnv:
    """
    Simulated Environment for Options Trading (The Wheel Strategy).
    State: [Stock Price, Cash, Shares Held, Option Type (0=None, 1=Put, 2=Call), Option Strike, Option Expiry (Time), IV, Portfolio Value, 0, 0]
    Action: [Hold, Sell Put, Buy Back Put, Sell Call, Buy Back Call]
    Reward: Change in Portfolio Value (Profit/Loss)
    """
    def __init__(self, initial_cash=10000.0, stock_price=100.0, iv=0.2, r=0.05):
        self.state_dim = 10
        self.action_dim = 5
        self.initial_cash = initial_cash
        self.initial_stock_price = stock_price
        self.initial_iv = iv
        self.r = r # Risk free rate
        self.reset()

    def reset(self):
        self.current_step = 0

        # Market State
        self.stock_price = self.initial_stock_price
        self.iv = self.initial_iv

        # Portfolio State
        self.cash = self.initial_cash
        self.shares = 0
        # Option Position: We assume max 1 short position for simplicity in this env
        self.short_option_type = None # 'put', 'call', or None
        self.short_option_strike = 0.0
        self.short_option_time = 0.0 # Time to maturity in years

        self.prev_portfolio_value = self._get_portfolio_value()

        return self._get_obs()

    def _get_portfolio_value(self):
        """Calculates Net Liquidation Value"""
        val = self.cash + (self.shares * self.stock_price)

        if self.short_option_type:
            # We are short, so this is a liability (negative value)
            opt_price = black_scholes_price(
                self.short_option_type,
                self.stock_price,
                self.short_option_strike,
                self.short_option_time,
                self.r,
                self.iv
            )
            # Standard contract size is 100
            val -= opt_price * 100

        return val

    def _get_obs(self):
        # Map internal state to vector
        # 0: Stock Price
        # 1: Cash
        # 2: Shares
        # 3: Option Type (0: None, 1: Put, -1: Call) - Encoded numerically
        # 4: Option Strike
        # 5: Option Time
        # 6: IV
        # 7: Portfolio Value
        # 8: Unused
        # 9: Unused

        opt_type_code = 0
        if self.short_option_type == 'put': opt_type_code = 1
        elif self.short_option_type == 'call': opt_type_code = -1

        obs = np.zeros(self.state_dim)
        obs[0] = self.stock_price
        obs[1] = self.cash
        obs[2] = self.shares
        obs[3] = opt_type_code
        obs[4] = self.short_option_strike
        obs[5] = self.short_option_time
        obs[6] = self.iv
        obs[7] = self._get_portfolio_value()

        return obs

    def step(self, action):
        self.current_step += 1

        # 1. Update Market (Simple Random Walk for Price, Time Decay)
        # Price drift/volatility
        dt = 1/252.0 # One trading day
        pct_change = np.random.normal(0, self.iv * np.sqrt(dt))
        self.stock_price *= (1 + pct_change)

        # Time decay
        if self.short_option_type:
            self.short_option_time -= dt

        # 2. Handle Expiration/Assignment logic BEFORE Action
        # If option expires (Time <= 0)
        if self.short_option_type and self.short_option_time <= 0:
            if self.short_option_type == 'put':
                # Put: If S < K, assigned. Buy shares at K.
                if self.stock_price < self.short_option_strike:
                    cost = self.short_option_strike * 100
                    self.cash -= cost
                    self.shares += 100
                    # print(f"Assigned on Put. Bought 100 shares at {self.short_option_strike}")
                else:
                    # Expired worthless. Keep premium (already in cash).
                    pass
            elif self.short_option_type == 'call':
                # Call: If S > K, assigned. Sell shares at K.
                if self.stock_price > self.short_option_strike:
                    revenue = self.short_option_strike * 100
                    self.cash += revenue
                    self.shares -= 100
                    # print(f"Assigned on Call. Sold 100 shares at {self.short_option_strike}")
                else:
                    # Expired worthless
                    pass

            # Close position
            self.short_option_type = None
            self.short_option_strike = 0.0
            self.short_option_time = 0.0

        # 3. Execute Action
        # Actions: 0: Hold, 1: Sell Put, 2: Buy Back Put, 3: Sell Call, 4: Buy Back Call

        # Helper for transaction cost or slippage could be added here

        if action == 1: # Sell Put
            if self.short_option_type is None:
                # Sell ATM Put, 30 DTE
                self.short_option_type = 'put'
                self.short_option_strike = self.stock_price # ATM
                self.short_option_time = 30/365.0

                # Receive Premium
                premium = black_scholes_price('put', self.stock_price, self.short_option_strike, self.short_option_time, self.r, self.iv)
                self.cash += premium * 100

        elif action == 2: # Buy Back Put
            if self.short_option_type == 'put':
                # Buy back at current market price
                cost = black_scholes_price('put', self.stock_price, self.short_option_strike, self.short_option_time, self.r, self.iv)
                self.cash -= cost * 100

                self.short_option_type = None
                self.short_option_strike = 0.0
                self.short_option_time = 0.0

        elif action == 3: # Sell Call
            if self.short_option_type is None and self.shares >= 100: # Covered Call only
                # Sell ATM Call, 30 DTE
                self.short_option_type = 'call'
                self.short_option_strike = self.stock_price # ATM
                self.short_option_time = 30/365.0

                # Receive Premium
                premium = black_scholes_price('call', self.stock_price, self.short_option_strike, self.short_option_time, self.r, self.iv)
                self.cash += premium * 100

        elif action == 4: # Buy Back Call
            if self.short_option_type == 'call':
                cost = black_scholes_price('call', self.stock_price, self.short_option_strike, self.short_option_time, self.r, self.iv)
                self.cash -= cost * 100

                self.short_option_type = None
                self.short_option_strike = 0.0
                self.short_option_time = 0.0

        # 4. Calculate Reward
        current_portfolio_value = self._get_portfolio_value()
        reward = current_portfolio_value - self.prev_portfolio_value
        self.prev_portfolio_value = current_portfolio_value

        # 5. Check Done
        done = self.current_step > 100 # End episode after 100 days

        return self._get_obs(), reward, done, {}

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
