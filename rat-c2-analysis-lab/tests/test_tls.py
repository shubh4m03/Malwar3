import datetime
import importlib.util
import ipaddress
import ssl
import tempfile
import unittest
import asyncio
from pathlib import Path

from demo import Lab


@unittest.skipUnless(importlib.util.find_spec("cryptography"), "optional certificate generator unavailable")
class SecureTransport(unittest.IsolatedAsyncioTestCase):
    async def test_tls_disconnect_preserves_peer(self):
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import NameOID

        key = ec.generate_private_key(ec.SECP256R1())
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Loopback lab")])
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now-datetime.timedelta(minutes=1))
                .not_valid_after(now+datetime.timedelta(hours=1))
                .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
                               critical=False).sign(key, hashes.SHA256()))
        with tempfile.TemporaryDirectory() as tmp:
            pem, private = Path(tmp)/"cert.pem", Path(tmp)/"key.pem"
            pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
            private.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                  serialization.NoEncryption()))
            server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            server.load_cert_chain(pem, private)
            lab = Lab(["one"], ssl.create_default_context(cafile=str(pem)))
            await lab.hub.start(server)
            try:
                lab.launch("one")
                async with asyncio.timeout(4):
                    while "one" not in lab.hub.sessions:
                        await asyncio.sleep(.02)
                await lab.stop(["one"])
                async with asyncio.timeout(4):
                    while lab.hub.events[-1]["frame"]["type"] != "disconnected":
                        await asyncio.sleep(.02)
                self.assertEqual(lab.hub.events[0]["peer"], lab.hub.events[-1]["peer"])
            finally:
                await lab.stop(list(lab.tasks))
                lab.hub.listener.close()
                await lab.hub.listener.wait_closed()

