"""SAMPLE: Numinous (SN6) validator request to the Desearch X Search API.

This file is a sample. It has not been run as a validated live request.
It shows the validator request block from the Numinous guide on desearch.ai.
To run it you need a whitelisted SN6 validator hotkey in the local bittensor
wallet "validator"/"default", and real miner values in place of the four
X-Miner-* placeholders below.
pip install requests bittensor-wallet
"""
from datetime import datetime, timezone
import requests
from bittensor_wallet import Wallet

# Sign timestamp with validator hotkey
wallet = Wallet(name="validator", hotkey="default")
keypair = wallet.get_hotkey()
validator_timestamp = datetime.now(timezone.utc).isoformat()
validator_signature = keypair.sign(validator_timestamp.encode("utf-8")).hex()
validator_hotkey = keypair.ss58_address

headers = {
    "X-Validator-Hotkey": validator_hotkey,
    "X-Validator-Signature": validator_signature,
    "X-Validator-Timestamp": validator_timestamp,

    # Forward miner signature info
    "X-Miner-Signature": 'signature',
    "X-Miner-Code": 'code',
    "X-Miner-Hotkey": 'hotkey',
    "X-Miner-Coldkey": 'coldkey',
}


response = requests.get(
    "https://api.desearch.ai/twitter",
    headers=headers,
    params={"query": "crypto", "sort": "Top", "count": 20},
)

print(response.status_code, response.text)

