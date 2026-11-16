# Stepper motor control for 28BYJ-48
from machine import Pin
from time import sleep_ms

IN1 = Pin(32, Pin.OUT)
IN2 = Pin(33, Pin.OUT)
IN3 = Pin(25, Pin.OUT)
IN4 = Pin(26, Pin.OUT)
pins = [IN1, IN2, IN3, IN4]

sequence = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
rev_sequence = sequence[::-1]

def rotate_motor(steps=512, clockwise=True):
    """Rotates the stepper motor a specific number of steps."""
    seq_to_use = sequence if clockwise else rev_sequence
    
    for _ in range(steps):
        for step in seq_to_use:
            for i in range(4):
                pins[i].value(step[i])
            sleep_ms(2)
            
    # Turn off coils to prevent heating
    for p in pins:
        p.value(0)