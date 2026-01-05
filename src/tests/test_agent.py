import unittest
import numpy as np
from src.ai.agent import OptionsTradingEnv

class TestOptionsTradingEnv(unittest.TestCase):
    def setUp(self):
        self.env = OptionsTradingEnv()

    def test_reset(self):
        state = self.env.reset()
        self.assertEqual(len(state), 10)
        self.assertGreaterEqual(state[0], 90.0) # S
        self.assertLessEqual(state[0], 110.0)
        self.assertEqual(state[5], 10000.0) # Cash

    def test_step_hold(self):
        self.env.reset()
        # Hold action
        state, reward, done, info = self.env.step(0)
        self.assertEqual(len(state), 10)
        self.assertFalse(done)
        # S should have changed (or at least could have, but let's check it's not None)
        self.assertIsNotNone(state[0])

    def test_sell_put(self):
        self.env.reset()
        # Sell Put
        state, reward, done, info = self.env.step(1)
        # Cash should increase
        self.assertGreater(state[5], 10000.0)
        # OptPos should be -1
        self.assertEqual(state[7], -1)

    def test_expiration(self):
        self.env.reset()
        # Fast forward time
        self.env.T = 0.0001
        self.env.dt = 0.0002
        state, reward, done, info = self.env.step(0)
        self.assertTrue(done)

if __name__ == '__main__':
    unittest.main()
