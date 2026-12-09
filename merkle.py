from hashlib import sha256


def merkle_root(transactions):
    """Compute Merkle root over a list of transaction strings using SHA-256."""
    if not transactions:
        return sha256(b'').hexdigest()

    leaves = [sha256(str(tx).encode('utf-8')).hexdigest() for tx in transactions]

    while len(leaves) > 1:
        if len(leaves) % 2 == 1:
            leaves.append(leaves[-1])
        leaves = [
            sha256((leaves[i] + leaves[i + 1]).encode('utf-8')).hexdigest()
            for i in range(0, len(leaves), 2)
        ]

    return leaves[0]
