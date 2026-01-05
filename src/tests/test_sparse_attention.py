
import unittest
import torch
import torch.nn as nn
from src.ai.agent import SparseAttention, Agent

class TestSparseAttention(unittest.TestCase):
    def setUp(self):
        self.embed_dim = 128
        self.num_heads = 4
        self.window_size = 4
        self.model = SparseAttention(self.embed_dim, self.num_heads, self.window_size)

    def test_single_sequence(self):
        # Test case matching Agent usage (L=1)
        x = torch.randn(1, 128)
        output = self.model(x)
        self.assertEqual(output.shape, (1, 128))

    def test_batched_sequence(self):
        # Test case for future usage (L=20, N=5)
        L = 20
        N = 5
        x = torch.randn(L, N, 128)
        output = self.model(x)
        self.assertEqual(output.shape, (L, N, 128))

    def test_mask_correctness(self):
        # Verify the mask is generating the correct band
        L = 10
        model = SparseAttention(self.embed_dim, self.num_heads, window_size=2)
        mask = model._get_mask(L, torch.device('cpu'))

        # Check diagonal
        self.assertTrue(torch.all(torch.diag(mask)))
        # Check off-diagonal 1 and 2
        self.assertTrue(torch.all(torch.diag(mask, 1)))
        self.assertTrue(torch.all(torch.diag(mask, 2)))
        self.assertTrue(torch.all(torch.diag(mask, -1)))
        self.assertTrue(torch.all(torch.diag(mask, -2)))

        # Check outside window (dist 3)
        self.assertFalse(torch.any(torch.diag(mask, 3)))
        self.assertFalse(torch.any(torch.diag(mask, -3)))

    def test_output_values(self):
        # Create a deterministic case to check if reshaping scrambles data
        embed_dim = 4
        num_heads = 2
        model = SparseAttention(embed_dim, num_heads, window_size=1)

        # Initialize weights to identity for qkv and out_proj
        with torch.no_grad():
            model.qkv.weight.zero_()
            model.qkv.bias.zero_()
            W = torch.zeros(3*embed_dim, embed_dim)
            W[0:embed_dim, :] = torch.eye(embed_dim)
            W[embed_dim:2*embed_dim, :] = torch.eye(embed_dim)
            W[2*embed_dim:3*embed_dim, :] = torch.eye(embed_dim)
            model.qkv.weight.copy_(W)
            model.out_proj.weight.copy_(torch.eye(embed_dim))
            model.out_proj.bias.zero_()

        x = torch.tensor([[1.0, 0.0, 10.0, 0.0], [0.0, 1.0, 0.0, 10.0]]) # L=2, E=4
        # Head 1 (indices 0,1) sees values 1,0 (pos 0) and 0,1 (pos 1)
        # Head 2 (indices 2,3) sees values 10,0 (pos 0) and 0,10 (pos 1)

        out = model(x)

        # With correct reshaping and window_size=1 (full attention for L=2):
        # Output should be average of inputs if dot product is 0?
        # Q = K = X.
        # Head 1:
        # q0 = [1,0], k0 = [1,0]. Dot = 1.
        # q0 = [1,0], k1 = [0,1]. Dot = 0.
        # Softmax([1, 0]) -> [0.73, 0.27] approx.
        # Out0 = 0.73*[1,0] + 0.27*[0,1] = [0.73, 0.27].

        # Head 2:
        # q0 = [10,0], k0 = [10,0]. Dot = 100.
        # q0 = [10,0], k1 = [0,10]. Dot = 0.
        # Softmax([100, 0]) -> [1.0, 0.0] approx.
        # Out0 = 1.0*[10,0] + 0.0*[0,10] = [10, 0].

        # Combined Out0: [0.73, 0.27, 10.0, 0.0].

        # If reshaping was scrambled:
        # e.g. Head 1 gets [1, 0] from pos 0 and [10, 0] from pos 1? (If dimensions swapped)
        # Then attention patterns would differ.

        # Let's check Head 2 output (indices 2,3).
        # Should be close to [10.0, 0.0] because attention is very sharp (100 vs 0).

        head2_out0 = out[0, 2:]
        self.assertTrue(torch.allclose(head2_out0, torch.tensor([10.0, 0.0]), atol=1e-1))

        head2_out1 = out[1, 2:]
        # q1 = [0,10], k0=[10,0], k1=[0,10].
        # Dot: k0->0, k1->100.
        # Softmax([0, 100]) -> [0.0, 1.0].
        # Out1 = [0, 10].
        self.assertTrue(torch.allclose(head2_out1, torch.tensor([0.0, 10.0]), atol=1e-1))

class TestAgentIntegration(unittest.TestCase):
    def test_agent_forward(self):
        agent = Agent(state_dim=10, action_dim=5)
        state = torch.randn(10)
        action = agent.act(state)
        # Verify action is valid
        self.assertIsInstance(action, int)
        self.assertTrue(0 <= action < 5)

if __name__ == '__main__':
    unittest.main()
