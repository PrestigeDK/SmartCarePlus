from machine import reset
from time import sleep_ms
from components.stepper_motor import rotate_motor
from components.rfid_rc522 import RFIDReader
from components.lcd_display import LCDDisplay
from communication.uart_handler import UARTHandler


lcd = LCDDisplay()
rfid = RFIDReader()
uart = UARTHandler()

def safe_dispense():
    max_attempts = 3
    for attempt in range(1, max_attempts + 1):
        try:
            lcd.show_message(f"{attempt}/{max_attempts}", "Uddeler medicin")
            rotate_motor(512, True)
            return True
        except Exception as e:
            print(f"Warning: Dispense error (attempt {attempt}): {e}")
            sleep_ms(1000) 
            
    return False

lcd.show_message("Klar", "Venter på dosis...")

# Main loop with automatic restart and error handling
while True:
    try:
        # 1. Check for incoming UART commands from the Raspberry Pi server
        raw_command = uart.receive_data()
        if raw_command:
            command = raw_command.strip().upper()
            
            if command == "DISPENSE":
                print("Secure command received: DISPENSE")
                success = safe_dispense()
                
                if success:
                    uart.send_data("STATUS:SUCCESS")
                    lcd.show_message("Medicin klar", "Hent venligst")
                else:
                    print("CRITICAL: Dispense failed after multiple attempts.")
                    uart.send_data("STATUS:ERROR_DISPENSE_FAILED")
                    lcd.show_message("Fejl!", "Genstarter system...")
                    sleep_ms(2000)
                    reset()
                
                sleep_ms(2000)
                lcd.show_message("Klar", "Venter på dosis...")
            else:
                print(f"WARNING: Unknown command received: {command}")

        # 2. Staff RFID override
        card_id = rfid.read_card()
        if card_id:
            clean_card_id = str(card_id).strip()
            if len(clean_card_id) > 0:
                lcd.show_message("Personale-access", "Godkendt")
                print(f"Security: Staff card scanned ({clean_card_id})")
                
                success = safe_dispense()
                
                if success:
                    uart.send_data(f"DISPENSED:STAFF_OVERRIDE:{clean_card_id}")
                    lcd.show_message("Manuel udlevering", "Logget i system")
                else:
                    uart.send_data("STATUS:ERROR_OVERRIDE_FAIL")
                    lcd.show_message("Fejl!", "Genstarter system...")
                    sleep_ms(2000)
                    reset() 
                
                sleep_ms(2000)
                lcd.show_message("Klar", "Venter på dosis...")

    except Exception as e:
        print(f"CRITICAL ERROR in main loop: {e}")
        lcd.show_message("Systemfejl", "Genstarter...")
        sleep_ms(3000)
        reset() 

    sleep_ms(100)