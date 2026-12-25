from smbus2 import SMBus, i2c_msg


class I2CBus(SMBus):
    def fetch(self, address, length):
        """Read bytes without sending a register byte first, as TE's note shows."""
        message = i2c_msg.read(address, length)
        self.i2c_rdwr(message)
        return list(message)
