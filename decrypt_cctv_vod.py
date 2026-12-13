"""CCTV VOD decryptor (aligned with _CNTV_jsdecVOD8 / 0x0466d8).
Supports private NAL (typ == 25, 0x79 <b1> <b2> <mode>):
  - nal[2] == 1, mode == 9  (79 ?? 01 09): KeeLoq16 (typ==1) / TEA16 (typ!=1), 6-entry step (% 6), range(64, len-16, step)
  - nal[2] == 1, mode == 10 (79 ?? 01 0a): frame-counter adaptive key offset (<=10: start; >10: len//10 & k[0]^=0x10),
    9-entry step (% 9), KeeLoq(16 or 528 rounds if u32(k[:4])&1) for typ==1, TEA16 or 28-round <<3/>>6 TEA for typ!=1
  - nal[2] == 1, mode == 6 / <9 / >10 and nal[2] != 1: recognized as header/legacy modes (slice payload passed through)
Usage: python3 decrypt_cctv_vod.py input.bin output.ts
Requires companion tool.py (or decrypt_cctv_ts.py).
"""
import re, struct, sys, json, hashlib
from pathlib import Path
try:
    import decrypt_cctv_ts as ts
    from decrypt_cctv_ts import tea16_decrypt
except ImportError:
    import tool as ts
    from tool import tea16_decrypt

def keeloq_decrypt(block, key, rounds=16):
    x = int.from_bytes(block, 'little')
    k = int.from_bytes(key[:8], 'little')
    for r in range(rounds):
        idx = (x & 1) | ((x >> 7) & 2) | ((x >> 17) & 4) | ((x >> 22) & 8) | ((x >> 26) & 16)
        bit = ((x >> 31) ^ (x >> 15) ^ (k >> ((rounds - 1 - r) & 63)) ^ (0x3a5c742e >> idx)) & 1
        x = ((x << 1) | bit) & 0xffffffff
    return x.to_bytes(4, 'little')

def keeloq16(block, key):
    return keeloq_decrypt(block, key, 16)

def tea_v22_decrypt(block, key_words, delta=0x9e3779b9, rounds=28):
    v0, v1 = struct.unpack('<2I', block)
    s = (delta * rounds) & 0xffffffff
    for _ in range(rounds):
        v1 = (v1 - ((((v0 << 3) + key_words[2]) ^ (v0 + s) ^ ((v0 >> 6) + key_words[3])) & 0xffffffff)) & 0xffffffff
        v0 = (v0 - ((((v1 << 3) + key_words[0]) ^ (v1 + s) ^ ((v1 >> 6) + key_words[1])) & 0xffffffff)) & 0xffffffff
        s = (s - delta) & 0xffffffff
    return struct.pack('<2I', v0, v1)

def dec(n, marker=(1, 1, 9), pkt_idx=0, custom_delta=0):
    if n[0] & 31 not in (1, 5) or len(n) <= 128:
        return n
    b = bytearray(re.sub(b'\x00\x00\x03(?=[\x00-\x03])', b'\0\0', n))
    if len(b) <= 128:
        return bytes(b)
    _, b2, mode = marker
    if b2 != 1 or mode not in (9, 10):
        # mode == 6 (0xf3ea0) and mode < 9 / > 10 / b2 != 1 (0xdbd9c) only process 32B/16B header metadata
        return bytes(b)
    typ = b[0] & 31
    if mode == 9:
        start = 5 if typ == 5 else 1
        k = bytes(b[start:start + 16])
        k0 = int.from_bytes(k[:4], 'little')
        step = [k[j] | (160 + 32 * j) for j in range(6)][k0 % 6]
        kw = struct.unpack('<4I', k)
        for p in range(64, len(b) - 16, step):
            if typ == 1:
                b[p:p + 4] = keeloq_decrypt(bytes(b[p:p + 4]), k, 16)
            else:
                b[p:p + 8] = tea16_decrypt(bytes(b[p:p + 8]), kw)
        return bytes(b)
    # mode == 10 (0x0a)
    if pkt_idx > 10:
        start = len(b) // 10
        k = bytes(b[start:start + 16])
        k0_byte = k[0] ^ 0x10
    else:
        start = 5 if typ == 5 else 1
        k = bytes(b[start:start + 16])
        k0_byte = k[0]
    k0 = int.from_bytes(k[:4], 'little')
    step_table = [
        k0_byte | 0xa0, k[1] | 0xc0, k[2] | 0xe0,
        k[3] | 0x100, k[4] | 0x120, k[5] | 0x140,
        k[6] | 0x150, k[7] | 0x160, k[8] | 0x170,
    ]
    step = step_table[k0 % 9]
    kw = struct.unpack('<4I', k)
    for p in range(64, len(b) - 16, step):
        if typ == 1:
            rounds = 528 if (k0 & 1) else 16
            b[p:p + 4] = keeloq_decrypt(bytes(b[p:p + 4]), k, rounds)
        else:
            if custom_delta:
                b[p:p + 8] = tea_v22_decrypt(bytes(b[p:p + 8]), kw, delta=custom_delta, rounds=28)
            else:
                b[p:p + 8] = tea16_decrypt(bytes(b[p:p + 8]), kw)
    return bytes(b)

def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    data = Path(sys.argv[1]).read_bytes()
    packets = ts.split_packets(data)
    pid = ts.find_h264_pid(packets)
    groups = ts.video_pes_groups(packets, pid)
    marker = None
    pkt_idx = 0
    counts = {}
    slices = 0
    modes_seen = []
    for indices in groups:
        pes = b"".join(bytes(packets[i][ts.payload_start(packets[i]):]) for i in indices)
        hl = 9 + pes[8]
        es = pes[hl:]
        matches = list(ts.START_CODE.finditer(es))
        out = []
        for j, m in enumerate(matches):
            end = matches[j + 1].start() if j + 1 < len(matches) else len(es)
            n = es[m.end():end].rstrip(b"\0")
            if not n:
                continue
            typ = n[0] & 31
            counts[typ] = counts.get(typ, 0) + 1
            if typ == 25:
                if len(n) < 4:
                    raise ValueError("Truncated private NAL marker")
                marker = (n[1], n[2], n[3])
                pkt_idx += 1
                sig = n[:4].hex()
                if sig not in modes_seen:
                    modes_seen.append(sig)
                continue
            if typ in (1, 5) and len(n) > 128:
                if marker is None:
                    raise ValueError("Missing private NAL mode marker")
                n = dec(n, marker=marker, pkt_idx=pkt_idx)
                pkt_idx += 1
                slices += 1
            out.append(m.group() + n)
        body = b"".join(out)
        header = bytearray(pes[:hl])
        if int.from_bytes(header[4:6], "big"):
            header[4:6] = (len(header) + len(body) - 6).to_bytes(2, "big")
        ts.write_pes_to_original_slots(packets, indices, bytes(header) + body)
    ts.normalize_video_cc(packets, pid)
    result = b"".join(packets)
    Path(sys.argv[2]).write_bytes(result)
    print(json.dumps({
        "video_pid": pid,
        "video_pes": len(groups),
        "nal_counts": counts,
        "private_nal_modes": modes_seen,
        "decrypted_slices": slices,
        "input_sha256": hashlib.sha256(data).hexdigest(),
        "output_sha256": hashlib.sha256(result).hexdigest(),
    }, indent=2))

if __name__ == "__main__":
    main()
