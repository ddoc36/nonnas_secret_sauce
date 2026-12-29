"""Signs an APK with your own key (APK Signature Scheme v2, Android 7 and newer), without the Android tools.

    python sign_apk.py                                          build/NSS-unsigned.apk -> NSS.apk; a window asks for the key file
    python sign_apk.py unsigned.apk your-key.jks NSS.apk        the same, with your own paths
    python sign_apk.py --new-key my-key.jks                     makes a new key, then signs build/NSS-unsigned.apk with it -> NSS.apk
    python sign_apk.py --verify NSS.apk                         checks an APK and shows the fingerprint of its key

It asks for the password of the key and never saves it. Needs only the "cryptography" package. The key must be in PKCS12 format, the one keytool has made since Java 9.
"""
import datetime
import getpass
import hashlib
import struct
import sys
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs12

MAGIC, V2, RSA_SHA256 = b"APK Sig Block 42", 0x7109871A, 0x0103
SPKI = (serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)


def pre(b):                                                       # length-prefixed bytes
    return struct.pack("<I", len(b)) + b


def split(b):                                                     # a sequence of length-prefixed items
    out = []
    while b:
        n = struct.unpack_from("<I", b)[0]
        if len(b) < 4 + n:
            raise ValueError("damaged signature")
        out.append(b[4:4 + n])
        b = b[4 + n:]
    return out


def parts(apk):
    """(files, signing block or b"", central directory, end record)"""
    end = apk.rfind(b"PK\x05\x06")
    size, start = struct.unpack_from("<II", apk, end + 12)
    if end < 0 or start + size != end:
        raise ValueError("not a valid APK")
    block = b""
    if apk[start - 16:start] == MAGIC:
        block = apk[start - struct.unpack_from("<Q", apk, start - 24)[0] - 8:start]
    return apk[:start - len(block)], block, apk[start:end], apk[end:]


def digest(files, directory, end):
    end = end[:16] + struct.pack("<I", len(files)) + end[20:]     # signed as if the signing block were not there
    chunks = [s[i:i + 2 ** 20] for s in (files, directory, end) for i in range(0, len(s), 2 ** 20)]
    top = b"".join(hashlib.sha256(b"\xa5" + struct.pack("<I", len(c)) + c).digest() for c in chunks)
    return hashlib.sha256(b"\x5a" + struct.pack("<I", len(chunks)) + top).digest()


def sign(apk, key, cert):
    files, _, directory, end = parts(apk)
    signed = (pre(pre(struct.pack("<I", RSA_SHA256) + pre(digest(files, directory, end))))
              + pre(pre(cert.public_bytes(serialization.Encoding.DER))) + pre(b""))
    signature = key.sign(signed, padding.PKCS1v15(), hashes.SHA256())
    signer = pre(signed) + pre(pre(struct.pack("<I", RSA_SHA256) + pre(signature))) + pre(cert.public_key().public_bytes(*SPKI))
    value = struct.pack("<I", V2) + pre(pre(signer))
    pair = struct.pack("<Q", len(value)) + value
    size = struct.pack("<Q", len(pair) + 24)
    block = size + pair + size + MAGIC
    return files + block + directory + end[:16] + struct.pack("<I", len(files) + len(block)) + end[20:]


def verify(apk):
    """The SHA-256 fingerprint of the certificate; ValueError or InvalidSignature if anything is wrong."""
    files, block, directory, end = parts(apk)
    pos, value = 8, None
    while pos < len(block) - 24:
        n, kind = struct.unpack_from("<QI", block, pos)
        if kind == V2:
            value = block[pos + 12:pos + 8 + n]
        pos += 8 + n
    if value is None:
        raise ValueError("no version 2 signature")
    signers = split(split(value)[0])
    if len(signers) != 1:
        raise ValueError("one signer expected")
    signed, signatures, public = split(signers[0])
    sig = {struct.unpack_from("<I", s)[0]: s[8:] for s in split(signatures)}[RSA_SHA256]
    serialization.load_der_public_key(public).verify(sig, signed, padding.PKCS1v15(), hashes.SHA256())
    n = struct.unpack_from("<I", signed)[0]
    digests, rest = signed[4:4 + n], signed[4 + n:]
    n = struct.unpack_from("<I", rest)[0]
    cert = split(rest[4:4 + n])[0]
    if {struct.unpack_from("<I", d)[0]: d[8:] for d in split(digests)}[RSA_SHA256] != digest(files, directory, end):
        raise ValueError("the content was changed after signing")
    if x509.load_der_x509_certificate(cert).public_key().public_bytes(*SPKI) != public:
        raise ValueError("the certificate does not match the key")
    return hashlib.sha256(cert).hexdigest()


def new_key(path):
    """Makes a signing key and writes it to path, protected by a password typed by its owner. Returns (key, certificate)."""
    if path.exists():
        sys.exit(f"Stopped: {path} already exists. A key is never overwritten.")
    print("Choose a password for the new signing key: at least 10 characters, not your NSS master password.\nWrite it down: without it and the key file, future versions cannot update the app.")
    while True:
        password = getpass.getpass("New password (nothing is shown while you type): ")
        if len(password) < 10 or not password.isascii():
            print("At least 10 characters, without accents. Try again.")
        elif password != getpass.getpass("The same password again: "):
            print("The two passwords are different. Try again.")
        else:
            break
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "NSS")])
    start = datetime.datetime(2026, 1, 1)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(start).not_valid_after(start.replace(year=2076)).sign(key, hashes.SHA256()))
    data = pkcs12.serialize_key_and_certificates(b"dnmvault", key, cert, None, serialization.BestAvailableEncryption(password.encode()))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "xb") as f:
        f.write(data)
    return pkcs12.load_key_and_certificates(path.read_bytes(), password.encode())[:2]      # read back: the file really opens


def main(args):
    if len(args) in (2, 4) and args[0] == "--new-key":            # the other two: unsigned.apk NSS.apk
        here = Path(__file__).resolve().parent
        unsigned, out = map(Path, args[2:] or (here / "build" / "NSS-unsigned.apk", here.parents[1] / "NSS.apk"))
        apk = unsigned.read_bytes()
        data = sign(apk, *new_key(Path(args[1])))
        fingerprint = verify(data)
        out.write_bytes(data)
        print(f"Done: {out}\nKey file: {args[1]}\nKey fingerprint (SHA-256): {fingerprint}")
        return
    if len(args) == 2 and args[0] == "--verify":
        print("Valid. Key fingerprint (SHA-256):", verify(Path(args[1]).read_bytes()))
        return
    if not args:
        from tkinter import Tk, filedialog
        here, window = Path(__file__).resolve().parent, Tk()
        window.withdraw()
        window.attributes("-topmost", True)
        store = filedialog.askopenfilename(parent=window, title="Choose your signing key", filetypes=[("Signing key", "*.jks *.keystore *.p12 *.pfx"), ("All files", "*.*")])
        window.destroy()
        if not store:
            sys.exit("No key chosen. Nothing was changed.")
        args = [here / "build" / "NSS-unsigned.apk", store, here.parents[1] / "NSS.apk"]
    if len(args) != 3:
        sys.exit(__doc__)
    unsigned, store, out = map(Path, args)
    password = getpass.getpass(f"Password of {store.name} (nothing is shown while you type): ").encode()
    try:
        key, cert, _ = pkcs12.load_key_and_certificates(store.read_bytes(), password)
    except ValueError:
        sys.exit("Wrong password, or the key is in the old JKS format.")
    if key is None or cert is None:
        sys.exit("There is no key in this file.")
    data = sign(unsigned.read_bytes(), key, cert)
    fingerprint = verify(data)
    if out.exists():                                              # an update must have the same key as the app it replaces
        try:
            before = verify(out.read_bytes())
        except (ValueError, KeyError):
            before = fingerprint
        if before != fingerprint:
            sys.exit(f"Stopped: {out.name} was signed with another key. Android would refuse the update. Nothing was changed.")
    out.write_bytes(data)
    print(f"Done: {out}\nKey fingerprint (SHA-256): {fingerprint}")


if __name__ == "__main__":
    main(sys.argv[1:])
