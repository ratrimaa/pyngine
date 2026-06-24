"""Tests for the BloomFilter."""

import pytest
from pyngine.bloom import BloomFilter


class TestBloomFilter:
    def test_basic_add_and_contains(self) -> None:
        bf = BloomFilter(expected_items=1000, fp_rate=0.01)
        assert "hello" not in bf
        bf.add("hello")
        assert "hello" in bf

    def test_false_positive_rate(self) -> None:
        bf = BloomFilter(expected_items=10000, fp_rate=0.01)
        for i in range(10000):
            bf.add(f"item-{i}")

        # All inserted items should be found
        for i in range(10000):
            assert f"item-{i}" in bf

        # Check false positive rate on unseen items
        false_positives = sum(1 for i in range(10000) if f"unseen-{i}" in bf)
        assert false_positives / 10000 < 0.05  # generous bound

    def test_count(self) -> None:
        bf = BloomFilter(expected_items=100)
        assert len(bf) == 0
        bf.add("a")
        bf.add("b")
        assert len(bf) == 2

    def test_repr(self) -> None:
        bf = BloomFilter(expected_items=100)
        assert "BloomFilter" in repr(bf)

    def test_invalid_params(self) -> None:
        with pytest.raises(ValueError):
            BloomFilter(expected_items=0)
        with pytest.raises(ValueError):
            BloomFilter(fp_rate=0.0)
