from machine import Pin, SPI

class RFIDReader:
    def __init__(self):
        self.spi = SPI(1, baudrate=1000000, polarity=0, phase=0,
                       sck=Pin(18), mosi=Pin(23), miso=Pin(19))
        self.cs = Pin(21, Pin.OUT)
        self.rst = Pin(22, Pin.OUT)
        
    def read_card(self):
        """Reads card UID if present, returns it as a string or None."""
        return None