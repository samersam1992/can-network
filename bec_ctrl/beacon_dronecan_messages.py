import bitstruct

# --- LoraInfo Class ---
class LoraInfo:
    FORMAT = 'u8u8s8s8'  # frames_tx (uint8), frames_rx (uint8), RSSI (int8), SNR (int8)
    SIZE_BITS = 8 + 8 + 8 + 8  # 32 bits

    def __init__(self, frames_tx: int = 0, frames_rx: int = 0, RSSI: int = 0, SNR: int = 0):
        self.frames_tx = frames_tx
        self.frames_rx = frames_rx
        self.RSSI = RSSI
        self.SNR = SNR

    def __repr__(self):
        return f"LoraInfo(frames_tx={self.frames_tx}, frames_rx={self.frames_rx}, RSSI={self.RSSI}, SNR={self.SNR})"

    def encode(self) -> bytes:
        return bitstruct.pack(self.FORMAT, self.frames_tx, self.frames_rx, self.RSSI, self.SNR)

    @classmethod
    def decode(cls, buffer: bytes, offset_bits: int):
        values = bitstruct.unpack_from(cls.FORMAT, buffer, offset_bits)
        return cls(*values)


# --- GnssInfo Class ---
class GnssInfo:
    # longitude_deg_le8 (int37), latitude_deg_le8 (int37), sats_used (uint4), GNSS_status (uint2)
    FORMAT = 's37s37u4u2'
    SIZE_BITS = 37 + 37 + 4 + 2  # 80 bits

    def __init__(self, longitude_deg_le8: int = 0, latitude_deg_le8: int = 0, sats_used: int = 0, GNSS_status: int = 0):
        self.longitude_deg_le8 = longitude_deg_le8
        self.latitude_deg_le8 = latitude_deg_le8
        self.sats_used = sats_used
        self.GNSS_status = GNSS_status

    def __repr__(self):
        return f"GnssInfo(longitude={self.longitude_deg_le8}, latitude={self.latitude_deg_le8}, sats_used={self.sats_used}, GNSS_status={self.GNSS_status})"

    def encode(self) -> bytes:
        # For packing, bitstruct.pack takes values directly
        return bitstruct.pack(self.FORMAT, self.longitude_deg_le8, self.latitude_deg_le8, self.sats_used, self.GNSS_status)

    @classmethod
    def decode(cls, buffer: bytes, offset_bits: int):
        values = bitstruct.unpack_from(cls.FORMAT, buffer, offset_bits)
        return cls(*values)


# --- SetMode Class ---
class SetMode:
    # magic_number (uint40), void6 (padding), Bmode (uint2)
    FORMAT = 'u40p6u2'
    SIZE_BITS = 40 + 6 + 2  # 48 bits

    POWER_OFF = 0
    STANDBY = 1
    BEACON = 2
    LOCATOR = 3

    def __init__(self, magic_number: int = 0, Bmode: int = 0):
        self.magic_number = magic_number
        self.Bmode = Bmode

    def __repr__(self):
        return f"SetMode(magic_number={self.magic_number}, Bmode={self.Bmode})"

    def encode(self) -> bytes:
        # bitstruct.pack handles padding with 'p' format specifier
        return bitstruct.pack(self.FORMAT, self.magic_number, self.Bmode)

    @classmethod
    def decode(cls, buffer: bytes, offset_bits: int):
        values = bitstruct.unpack_from(cls.FORMAT, buffer, offset_bits)
        return cls(*values)


# --- Status Class ---
class Status:
    # Bmode (uint2), TxLinkInfo (uint2), void2 (padding), RxLinkInfo (uint2),
    # LocalLoraInfo (LoraInfo), LocalGnssInfo (GnssInfo), LocalBoardGnssInfo (GnssInfo),
    # RemoteLoraInfo (LoraInfo), RemoteGnssInfo (GnssInfo), RemoteBoardGnssInfo (GnssInfo)

    # Note: The void2 is handled by skipping 2 bits in the offset during decode/encode.
    # The total size is 2+2+2+2 + 2*LoraInfo.SIZE_BITS + 4*GnssInfo.SIZE_BITS = 8 + 64 + 320 = 392 bits
    SIZE_BITS = 2 + 2 + 2 + 2 + (2 * LoraInfo.SIZE_BITS) + (4 * GnssInfo.SIZE_BITS) # 392 bits

    def __init__(self, Bmode: int = 0, TxLinkInfo: int = 0, RxLinkInfo: int = 0,
                 LocalLoraInfo: LoraInfo = None, LocalGnssInfo: GnssInfo = None, LocalBoardGnssInfo: GnssInfo = None,
                 RemoteLoraInfo: LoraInfo = None, RemoteGnssInfo: GnssInfo = None, RemoteBoardGnssInfo: GnssInfo = None):
        self.Bmode = Bmode
        self.TxLinkInfo = TxLinkInfo
        self.RxLinkInfo = RxLinkInfo
        self.LocalLoraInfo = LocalLoraInfo or LoraInfo()
        self.LocalGnssInfo = LocalGnssInfo or GnssInfo()
        self.LocalBoardGnssInfo = LocalBoardGnssInfo or GnssInfo()
        self.RemoteLoraInfo = RemoteLoraInfo or LoraInfo()
        self.RemoteGnssInfo = RemoteGnssInfo or GnssInfo()
        self.RemoteBoardGnssInfo = RemoteBoardGnssInfo or GnssInfo()

    def __repr__(self):
        return (f"Status(\n"
                f"    Bmode={self.Bmode}, TxLinkInfo={self.TxLinkInfo}, RxLinkInfo={self.RxLinkInfo},\n"
                f"    LocalLoraInfo={self.LocalLoraInfo},\n"
                f"    LocalGnssInfo={self.LocalGnssInfo},\n"
                f"    LocalBoardGnssInfo={self.LocalBoardGnssInfo},\n"
                f"    RemoteLoraInfo={self.RemoteLoraInfo},\n"
                f"    RemoteGnssInfo={self.RemoteGnssInfo},\n"
                f"    RemoteBoardGnssInfo={self.RemoteBoardGnssInfo}\n)")

    def encode(self) -> bytes:
        # Encode header fields
        header_format = 'u2u2p2u2' # Bmode, TxLinkInfo, void2, RxLinkInfo
        header_bytes = bitstruct.pack(header_format, self.Bmode, self.TxLinkInfo, self.RxLinkInfo)

        # Encode nested objects
        local_lora_bytes = self.LocalLoraInfo.encode()
        local_gnss_bytes = self.LocalGnssInfo.encode()
        local_board_gnss_bytes = self.LocalBoardGnssInfo.encode()
        remote_lora_bytes = self.RemoteLoraInfo.encode()
        remote_gnss_bytes = self.RemoteGnssInfo.encode()
        remote_board_gnss_bytes = self.RemoteBoardGnssInfo.encode()

        # Concatenate all bytes
        return header_bytes + \
               local_lora_bytes + \
               local_gnss_bytes + \
               local_board_gnss_bytes + \
               remote_lora_bytes + \
               remote_gnss_bytes + \
               remote_board_gnss_bytes

    @classmethod
    def decode(cls, buffer: bytes, offset_bits: int):
        current_offset = offset_bits

        # Decode header fields: Bmode (uint2), TxLinkInfo (uint2), void2, RxLinkInfo (uint2)
        header_format = 'u2u2p2u2'
        bmode, tx_link_info, rx_link_info = bitstruct.unpack_from(header_format, buffer, current_offset)
        current_offset += (2 + 2 + 2 + 2) # Advance past Bmode, TxLinkInfo, void2, RxLinkInfo

        local_lora_info = LoraInfo.decode(buffer, current_offset)
        current_offset += LoraInfo.SIZE_BITS

        local_gnss_info = GnssInfo.decode(buffer, current_offset)
        current_offset += GnssInfo.SIZE_BITS

        local_board_gnss_info = GnssInfo.decode(buffer, current_offset)
        current_offset += GnssInfo.SIZE_BITS

        remote_lora_info = LoraInfo.decode(buffer, current_offset)
        current_offset += LoraInfo.SIZE_BITS

        remote_gnss_info = GnssInfo.decode(buffer, current_offset)
        current_offset += GnssInfo.SIZE_BITS

        remote_board_gnss_info = GnssInfo.decode(buffer, current_offset)
        current_offset += GnssInfo.SIZE_BITS

        return cls(bmode, tx_link_info, rx_link_info,
                   local_lora_info, local_gnss_info, local_board_gnss_info,
                   remote_lora_info, remote_gnss_info, remote_board_gnss_info)


# --- Example Usage ---
import random

def sample_lora_info_msg() -> LoraInfo:
    return LoraInfo(
        frames_tx=random.randint(0, 2**8 - 1),
        frames_rx=random.randint(0, 2**8 - 1),
        RSSI=random.randint(-2**7, 2**7 - 1),
        SNR=random.randint(-2**7, 2**7 - 1)
    )

def sample_gnss_info_msg() -> GnssInfo:
    return GnssInfo(
        longitude_deg_le8=random.randint(-(2**36), 2**36 - 1),
        latitude_deg_le8=random.randint(-(2**36), 2**36 - 1),
        sats_used=random.randint(0, 2**4 - 1),
        GNSS_status=random.randint(0, 2**2 - 1)
    )

def sample_set_mode_msg() -> SetMode:
    return SetMode(
        magic_number=random.randint(0, 2**40 - 1),
        Bmode=random.randint(0, 2**2 - 1)
    )

def sample_status_msg() -> Status:
    return Status(
        Bmode=random.randint(0, 2**2 - 1),
        TxLinkInfo=random.randint(0, 2**2 - 1),
        RxLinkInfo=random.randint(0, 2**2 - 1),
        LocalLoraInfo=sample_lora_info_msg(),
        LocalGnssInfo=sample_gnss_info_msg(),
        LocalBoardGnssInfo=sample_gnss_info_msg(),
        RemoteLoraInfo=sample_lora_info_msg(),
        RemoteGnssInfo=sample_gnss_info_msg(),
        RemoteBoardGnssInfo=sample_gnss_info_msg()
    )

if __name__ == "__main__":
    print("--- Testing SetMode ---")
    original_set_mode = sample_set_mode_msg()
    print(f"Original SetMode: {original_set_mode}")
    encoded_set_mode = original_set_mode.encode()
    print(f"Encoded SetMode (hex): {encoded_set_mode.hex()}")
    decoded_set_mode = SetMode.decode(encoded_set_mode, 0)
    print(f"Decoded SetMode: {decoded_set_mode}")
    assert original_set_mode.magic_number == decoded_set_mode.magic_number and \
           original_set_mode.Bmode == decoded_set_mode.Bmode
    print("SetMode encoding/decoding successful!")

    print("\n--- Testing Status ---")
    original_status = sample_status_msg()
    print(f"Original Status: {original_status}")
    encoded_status = original_status.encode()
    print(f"Encoded Status (hex): {encoded_status.hex()}")
    decoded_status = Status.decode(encoded_status, 0)
    print(f"Decoded Status: {decoded_status}")

    # Assertions for Status message (can be very verbose, so just a few key ones)
    assert original_status.Bmode == decoded_status.Bmode
    assert original_status.TxLinkInfo == decoded_status.TxLinkInfo
    assert original_status.RxLinkInfo == decoded_status.RxLinkInfo
    assert original_status.LocalLoraInfo.frames_tx == decoded_status.LocalLoraInfo.frames_tx
    assert original_status.LocalGnssInfo.longitude_deg_le8 == decoded_status.LocalGnssInfo.longitude_deg_le8
    print("Status encoding/decoding successful (partial assertion)!")

    print("\nAll tests passed!")