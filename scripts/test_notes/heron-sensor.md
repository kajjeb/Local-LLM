# Project Heron: water-level sensor (test project)

Heron is a made-up hobby project: an ESP32-S3 that measures the water level in
the rain barrel with an ultrasonic sensor and sends it over ESP-NOW.

- Sensor: JSN-SR04T waterproof ultrasonic, mounted 12 cm above the full line.
- Reading every 15 minutes, then deep sleep. Battery: 2 x 18650 in parallel.
- Measured battery life: 41 days on one charge (test from 3 March to 13 April).
- Known problem: readings jump by 3-4 cm when it rains on the lid. Fix: take the
  median of 7 readings, not one.

The gateway node is called "Grebe" and sits in the garage.
