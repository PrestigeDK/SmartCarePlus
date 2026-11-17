""" Oversigt over alle tråde: mqtt, uart, Flask
"""
import logging
import os
import queue
import threading
import time

import psycopg


from api.routes import create_app
from db import repository

from mqtt.mqtt_connection import MQTTConnection
from uart.uart_connection import UARTConnection


