"""
RFID modul til SmartCare+ pilleboks.
Håndterer aflæsning af personalets RFID-brikker med en RC522-læser via SPI på ESP32.

Understøtter brikker med 4-byte UID (fx MIFARE Classic 1K), som er dem serveren
godkender. Driveren læser kun UID og bruger ikke brikkens hukommelse.
"""

import time

from machine import SPI, Pin

# RC522-registre (datablad afsnit 9)
COMMAND_REG = 0x01
COM_IRQ_EN_REG = 0x02
COM_IRQ_REG = 0x04
ERROR_REG = 0x06
FIFO_DATA_REG = 0x09
FIFO_LEVEL_REG = 0x0A
CONTROL_REG = 0x0C
BIT_FRAMING_REG = 0x0D
MODE_REG = 0x11
TX_CONTROL_REG = 0x14
TX_ASK_REG = 0x15
T_MODE_REG = 0x2A
T_PRESCALER_REG = 0x2B
T_RELOAD_REG_H = 0x2C
T_RELOAD_REG_L = 0x2D
VERSION_REG = 0x37

# Kommandoer til RC522
COMMAND_IDLE = 0x00
COMMAND_TRANSCEIVE = 0x0C
COMMAND_SOFT_RESET = 0x0F

# Kommandoer til brikken (ISO 14443-3)
PICC_REQUEST_A = 0x26
PICC_ANTICOLLISION_CL1 = (0x93, 0x20)
CASCADE_TAG = 0x88  # Første byte, hvis brikken har et UID på 7 eller 10 bytes

# Afbrydelser: 0x30 = modtaget/idle, 0x01 = timeren løb ud (ingen brik)
IRQ_ENABLE = 0x77
IRQ_DONE = 0x30
IRQ_TIMER = 0x01
# Protokol-, paritets-, CRC- og bufferfejl i ERROR_REG
ERROR_MASK = 0x1B
MAX_POLLS = 2000


class RFIDReader:
    """
    Klasse til at aflæse UID fra RFID-brikker med en RC522-læser.
    """

    def __init__(
        self,
        sck_pin: int = 14,
        mosi_pin: int = 13,
        miso_pin: int = 12,
        cs_pin: int = 15,
        rst_pin: int = 2,
    ):
        """
        Initialiserer SPI-forbindelsen, nulstiller læseren og tænder antennen.

        Args:
            sck_pin (int): GPIO-pinnummeret til SPI-clock.
            mosi_pin (int): GPIO-pinnummeret til SPI MOSI.
            miso_pin (int): GPIO-pinnummeret til SPI MISO.
            cs_pin (int): GPIO-pinnummeret til chip select (SDA på RC522).
            rst_pin (int): GPIO-pinnummeret til reset.

        Raises:
            RuntimeError: Hvis SPI ikke kan initialiseres, eller læseren ikke svarer.
        """
        try:
            self.spi = SPI(
                1,
                baudrate=1000000,
                polarity=0,
                phase=0,
                sck=Pin(sck_pin),
                mosi=Pin(mosi_pin),
                miso=Pin(miso_pin),
            )
            self.cs = Pin(cs_pin, Pin.OUT, value=1)
            self.rst = Pin(rst_pin, Pin.OUT, value=1)
            self._reset()
            version = self._read_register(VERSION_REG)
        except Exception as e:
            raise RuntimeError(f"Kunne ikke initialisere RFIDReader: {e}") from e

        # 0x00 eller 0xFF betyder, at der ikke er noget svar på SPI-bussen
        if version in (0x00, 0xFF):
            raise RuntimeError("RC522 svarer ikke. Tjek ledninger og strøm.")

    def read_uid(self) -> str | None:
        """
        Aflæser UID fra en brik, hvis der holdes en brik foran læseren.

        Returns:
            str | None: UID som fire hex-bytes adskilt af mellemrum, fx
                "A1 B2 C3 D4". None hvis der ikke er nogen brik, brikken har et
                længere UID, eller aflæsningen fejler.
        """
        try:
            if not self._request():
                return None

            uid = self._anticollision()
            if uid is None or uid[0] == CASCADE_TAG:
                return None

            return " ".join(f"{byte:02X}" for byte in uid)

        except Exception as e:
            print(f"Fejl under RFID-aflæsning: {e}")
            return None

    def _reset(self) -> None:
        """
        Nulstiller læseren og opsætter timer, modulation og antenne.
        """
        # Hardware-reset efterfulgt af software-reset
        self.rst.value(0)
        time.sleep_ms(50)
        self.rst.value(1)
        time.sleep_ms(50)
        self._write_register(COMMAND_REG, COMMAND_SOFT_RESET)
        time.sleep_ms(50)

        # Timeren afbryder efter ca. 25 ms, hvis ingen brik svarer
        self._write_register(T_MODE_REG, 0x8D)
        self._write_register(T_PRESCALER_REG, 0x3E)
        self._write_register(T_RELOAD_REG_L, 30)
        self._write_register(T_RELOAD_REG_H, 0)
        # 100 % ASK-modulation og CRC-startværdi 0x6363 (ISO 14443-3)
        self._write_register(TX_ASK_REG, 0x40)
        self._write_register(MODE_REG, 0x3D)
        # Tænd antennen (TX1 og TX2)
        self._set_bits(TX_CONTROL_REG, 0x03)

    def _request(self) -> bool:
        """
        Sender REQA og tjekker, om en brik svarer.

        Returns:
            bool: True hvis en brik er inden for rækkevidde.
        """
        # REQA er en kort ramme på kun 7 bit
        self._write_register(BIT_FRAMING_REG, 0x07)
        data, bits = self._transceive([PICC_REQUEST_A])
        # Brikken svarer med ATQA på præcis 16 bit
        return data is not None and bits == 16

    def _anticollision(self) -> bytes | None:
        """
        Henter brikkens UID med anticollision på cascade level 1.

        Returns:
            bytes | None: De fire UID-bytes, eller None hvis svaret er ugyldigt.
        """
        self._write_register(BIT_FRAMING_REG, 0x00)
        data, _ = self._transceive(list(PICC_ANTICOLLISION_CL1))
        if data is None or len(data) != 5:
            return None

        # Den femte byte er XOR af de fire UID-bytes (BCC)
        check = data[0] ^ data[1] ^ data[2] ^ data[3]
        if check != data[4]:
            return None
        return bytes(data[:4])

    def _transceive(self, send_data: list) -> tuple:
        """
        Sender data til brikken og venter på svaret.

        Args:
            send_data (list): De bytes der sendes.

        Returns:
            tuple: (svar som list eller None ved fejl, antal modtagne bits).
        """
        self._write_register(COM_IRQ_EN_REG, IRQ_ENABLE | 0x80)
        self._clear_bits(COM_IRQ_REG, 0x80)
        self._set_bits(FIFO_LEVEL_REG, 0x80)  # Tøm FIFO-bufferen
        self._write_register(COMMAND_REG, COMMAND_IDLE)

        for byte in send_data:
            self._write_register(FIFO_DATA_REG, byte)
        self._write_register(COMMAND_REG, COMMAND_TRANSCEIVE)
        self._set_bits(BIT_FRAMING_REG, 0x80)  # Start afsendelsen

        irq = 0
        for _ in range(MAX_POLLS):
            irq = self._read_register(COM_IRQ_REG)
            if irq & (IRQ_DONE | IRQ_TIMER):
                break
        self._clear_bits(BIT_FRAMING_REG, 0x80)

        # Timeren løb ud (ingen brik), eller der opstod en fejl
        if not irq & IRQ_DONE or irq & IRQ_TIMER:
            return None, 0
        if self._read_register(ERROR_REG) & ERROR_MASK:
            return None, 0

        level = self._read_register(FIFO_LEVEL_REG)
        last_bits = self._read_register(CONTROL_REG) & 0x07
        bits = (level - 1) * 8 + last_bits if last_bits else level * 8

        level = max(1, min(level, 16))
        data = [self._read_register(FIFO_DATA_REG) for _ in range(level)]
        return data, bits

    def _write_register(self, register: int, value: int) -> None:
        """
        Skriver én byte til et register.

        Args:
            register (int): Registerets adresse.
            value (int): Værdien der skrives.
        """
        self.cs.value(0)
        self.spi.write(bytes(((register << 1) & 0x7E, value & 0xFF)))
        self.cs.value(1)

    def _read_register(self, register: int) -> int:
        """
        Læser én byte fra et register.

        Args:
            register (int): Registerets adresse.

        Returns:
            int: Registerets værdi.
        """
        self.cs.value(0)
        self.spi.write(bytes((((register << 1) & 0x7E) | 0x80,)))
        value = self.spi.read(1)[0]
        self.cs.value(1)
        return value

    def _set_bits(self, register: int, mask: int) -> None:
        """
        Sætter de bits i et register, der er 1 i mask.

        Args:
            register (int): Registerets adresse.
            mask (int): De bits der sættes.
        """
        self._write_register(register, self._read_register(register) | mask)

    def _clear_bits(self, register: int, mask: int) -> None:
        """
        Nulstiller de bits i et register, der er 1 i mask.

        Args:
            register (int): Registerets adresse.
            mask (int): De bits der nulstilles.
        """
        self._write_register(register, self._read_register(register) & ~mask)
