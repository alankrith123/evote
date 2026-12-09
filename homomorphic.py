import json
import os
import pickle
from phe import paillier

KEY_FILE = 'paillier_keypair.pkl'


def load_or_generate_keys():
    """Load existing Paillier keypair from disk, or generate and save a new one."""
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, 'rb') as f:
            return pickle.load(f)
    print("[HE] Generating new 1024-bit Paillier keypair...")
    public_key, private_key = paillier.generate_paillier_keypair(n_length=1024)
    with open(KEY_FILE, 'wb') as f:
        pickle.dump((public_key, private_key), f)
    print(f"[HE] Keypair saved to {KEY_FILE}")
    return public_key, private_key


def encrypt_vote(candidate_name, candidate_list, public_key):
    """
    Encrypt a one-hot vote vector for candidate_name over candidate_list.
    Returns a dict: {candidate: {'ciphertext': str, 'exponent': int}}.
    """
    encrypted = {}
    for c in candidate_list:
        value = 1 if c == candidate_name else 0
        enc = public_key.encrypt(value)
        encrypted[c] = {
            'ciphertext': str(enc.ciphertext()),
            'exponent': enc.exponent,
        }
    return encrypted


def tally_encrypted(chain, candidate_list, public_key):
    """
    Homomorphically sum all ENCRYPTED_VOTE transactions across the chain.
    Returns {candidate: EncryptedNumber} — the encrypted total for each candidate.
    """
    totals = {c: public_key.encrypt(0) for c in candidate_list}
    for i in range(1, len(chain)):
        block = chain[i]
        for tx in block.transactions:
            try:
                data = json.loads(tx)
                if data.get('type') == 'ENCRYPTED_VOTE':
                    votes = data.get('votes', {})
                    for c in candidate_list:
                        if c in votes:
                            enc = paillier.EncryptedNumber(
                                public_key,
                                int(votes[c]['ciphertext']),
                                int(votes[c]['exponent']),
                            )
                            totals[c] = totals[c] + enc
            except (json.JSONDecodeError, ValueError, TypeError, KeyError):
                pass
    return totals


def decrypt_totals(encrypted_totals, private_key):
    """Decrypt homomorphic vote totals. Returns {candidate: int}."""
    return {c: private_key.decrypt(enc) for c, enc in encrypted_totals.items()}
