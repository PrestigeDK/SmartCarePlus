from time import sleep

from i2c_lcd import I2cLcd
from machine import I2C, Pin

# Opsætning af I2C-forbindelse
i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=400000)

# LCD-indstillinger
lcd_address = 0x27
lcd_rows = 4
lcd_columns = 20

lcd = I2cLcd(i2c, lcd_address, lcd_rows, lcd_columns)


def show_message():
    """Viser medicinpåmindelse på LCD-skærmen."""

    lcd.clear()

    lcd.move_to(0, 0)
    lcd.putstr("SmartCare+")

    lcd.move_to(0, 1)
    lcd.putstr("Medicin: 08:00")

    lcd.move_to(0, 2)
    lcd.putstr("Status: Klar")

    lcd.move_to(0, 3)
    lcd.putstr("Tag din medicin")


while True:
    show_message()
    sleep(5)
