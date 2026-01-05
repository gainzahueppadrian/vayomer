import unittest
import numpy as np
from src.ai.agent import OptionsTradingEnv

class TestOptionsTradingEnv(unittest.TestCase):
    def setUp(self):
        self.env = OptionsTradingEnv(initial_cash=10000.0, stock_price=100.0)

    def test_initial_state(self):
        obs = self.env.reset()
        self.assertEqual(len(obs), 10)
        self.assertEqual(obs[1], 10000.0) # Cash
        self.assertEqual(obs[7], 10000.0) # Portfolio Value

    def test_step_updates_state(self):
        self.env.reset()
        # Action 0: Hold
        next_state, reward, done, info = self.env.step(0)

        # Check if state changed (Price should drift)
        self.assertNotEqual(next_state[0], 100.0) # Stock price
        # Portfolio value might change slightly due to price drift but we have no positions
        self.assertEqual(next_state[7], 10000.0) # Value should be constant if only holding cash
        self.assertEqual(reward, 0.0)

    def test_sell_put_reward(self):
        self.env.reset()

        # Action 1: Sell Put
        next_state, reward, done, info = self.env.step(1)

        # Should have received premium in cash, but Portfolio Value = Cash - Liability
        # So immediate reward should be close to 0 (fair value exchange),
        # or exactly 0 if using mid-price and no spread.
        # However, next_state price drifted.

        # If price didn't move (hypothetically), reward is 0.
        # If price moves, option value changes.

        self.assertEqual(self.env.short_option_type, 'put')
        self.assertTrue(self.env.cash > 10000.0) # Premium received

        # Check that reward is not 1.0
        self.assertNotEqual(reward, 1.0)

    def test_expiration_assignment_put(self):
        # Force a state where expiration happens
        self.env.reset()
        # Sell Put
        self.env.step(1)
        strike = self.env.short_option_strike

        # Fast forward time to expiry
        self.env.short_option_time = 0.0001

        # Force price below strike for assignment
        self.env.stock_price = strike - 10.0

        # Step (Hold) - should trigger assignment
        obs, reward, done, info = self.env.step(0)

        # Should now have shares
        self.assertEqual(self.env.shares, 100)
        # Should have paid cash (Strike * 100)
        # Initial Cash + Premium - (Strike * 100)

        self.assertIsNone(self.env.short_option_type)
