import unittest
import torch
import torch.nn as nn
from src.ai.agent import NeuralMemory, Agent

class TestNeuralMemory(unittest.TestCase):
    def test_memory_write(self):
        mem = NeuralMemory(10, 16)
        input_data = torch.randn(16)

        # Test write logic
        original_mem = mem.memory.clone()
        mem.write(input_data)

        # Should change
        self.assertFalse(torch.equal(mem.memory, original_mem))

        # Batch test
        batch_input = torch.randn(5, 16)
        mem.write(batch_input)

        # Should execute without error

    def test_agent_forward(self):
        # Basic check that agent forward pass still works and memory read works
        agent = Agent(state_dim=10, action_dim=5)
        x = torch.randn(10)
        policy, value = agent.forward(x)
        self.assertEqual(policy.shape, (5,))
        self.assertEqual(value.shape, (1,))

if __name__ == '__main__':
    unittest.main()
