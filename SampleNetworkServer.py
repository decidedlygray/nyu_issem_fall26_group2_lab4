import threading
import matplotlib
matplotlib.use('TkAgg')
import matplotlib.pyplot as plt
import matplotlib.animation as animation
import infinc
import time
import math
import socket
import fcntl
import os
import errno
import random
import string
import hmac
from OpenSSL import SSL
from dotenv import load_dotenv
import secrets

load_dotenv()


class SmartNetworkThermometer (threading.Thread) :
    open_cmds = ["AUTH", "LOGOUT"]
    prot_cmds = ["SET_DEGF", "SET_DEGC", "SET_DEGK", "GET_TEMP", "UPDATE_TEMP"]


    def __init__ (self, source, updatePeriod, port, max_tokens=10, token_ttl_seconds=3600) :
        threading.Thread.__init__(self, daemon = True)
        #set daemon to be true, so it doesn't block program from exiting
        self.source = source
        self.updatePeriod = updatePeriod
        self.curTemperature = 0
        self.updateTemperature()

        ## update to tokens to limit
        self.max_tokens = max_tokens  # Maximum active sessions allowed defaults to 10
        self.token_ttl = token_ttl_seconds  # Expiration window defaults to 1 hour
        self.tokens = {}  # Map: token_string -> expiry_timestamp
        self.token_lock = threading.Lock()  # Thread-safety lock

        # Initialize pyOpenSSL DTLS Context
        ctx = SSL.Context(SSL.DTLS_METHOD)
        ctx.use_certificate_file("server.crt", SSL.FILETYPE_PEM)
        ctx.use_privatekey_file("server.key", SSL.FILETYPE_PEM)

        raw_socket = socket.socket(family=socket.AF_INET, type=socket.SOCK_DGRAM)
        raw_socket.bind(("127.0.0.1", port))

        # Wrap UDP socket using pyOpenSSL Connection
        self.serverSocket = SSL.Connection(ctx, raw_socket)
        fcntl.fcntl(raw_socket, fcntl.F_SETFL, os.O_NONBLOCK)

        self.deg = "K"

        # Load secret key from environment variable
        self.auth_secret = os.environ.get("INCUBATOR_AUTH_SECRET")
        if not self.auth_secret:
            raise ValueError(
                "Authentication Error"
        )

    ### Helper function for token management
    def _clean_expired_tokens(self):
        """Internal helper to remove expired tokens (Must be called inside lock)."""
        now = time.time()
        expired = [tok for tok, expiry in self.tokens.items() if now > expiry]
        for tok in expired:
            del self.tokens[tok]

    def setSource(self, source) :
        self.source = source

    def setUpdatePeriod(self, updatePeriod) :
        self.updatePeriod = updatePeriod

    def setDegreeUnit(self, s) :
        self.deg = s
        if self.deg not in ["F", "K", "C"] :
            self.deg = "K"

    def updateTemperature(self) :
        self.curTemperature = self.source.getTemperature()

    def getTemperature(self) :
        if self.deg == "C" :
            return self.curTemperature - 273
        if self.deg == "F" :
            return (self.curTemperature - 273) * 9 / 5 + 32

        return self.curTemperature

    def processOpenCommands(self, msg, addr):
        # for ref: open_cmds = ["AUTH", "LOGOUT"]
        cmd, sc, tail = msg.partition(';')
        cs = cmd.split(' ')
        if tail or len(cs) != 2:
            self.serverSocket.sendto(b"Bad Command\n", addr)
        elif cs[0] == "AUTH":
            # Replace Hardcoded Password with auth_secret from .env, and use hmac.compare_digest() to prevent timing attack.
            if hmac.compare_digest(cs[1].encode(), self.auth_secret.encode()) :
                with self.token_lock:
                    # Remove expired tokens to prevent memory issues
                    self._clean_expired_tokens()
                    # enforce maximum token limit
                    if len(self.tokens) >= self.max_tokens:
                        self.serverSocket.sendto(b"Server at Capacity\n", addr)
                        #continue
                        return
                    new_token = secrets.token_hex(16)
                    #new_token = (''.join(random.choice(string.ascii_uppercase + string.ascii_lowercase + string.digits) for _ in range(16)))

                    # Store token with their expiration timestamp
                    self.tokens[new_token] = time.time() + self.token_ttl

                    self.serverSocket.sendto(new_token.encode("utf-8"), addr)
            else:
                self.serverSocket.sendto("Incorrect password".encode("utf-8"), addr)
        elif cs[0] == "LOGOUT":
            with self.token_lock:
                token_to_remove = cs[1]
                if token_to_remove in self.tokens:
                    del self.tokens[token_to_remove]
        else : #unknown command
            self.serverSocket.sendto(b"Invalid Command\n", addr)


    # call from run after token check
    def processProtectedCommands(self, msg, addr) :
        # for ref: prot_cmds = ["SET_DEGF", "SET_DEGC", "SET_DEGK", "GET_TEMP", "UPDATE_TEMP"]
        cmds = msg.split(';')
        for c in cmds :
            if c == "SET_DEGF" :
                self.deg = "F"
            elif c == "SET_DEGC" :
                self.deg = "C"
            elif c == "SET_DEGK" :
                self.deg = "K"
            elif c == "GET_TEMP" :
                self.serverSocket.sendto(b"%f\n" % self.getTemperature(), addr)
            elif c == "UPDATE_TEMP" :
                self.updateTemperature()
            elif c :
                self.serverSocket.sendto(b"Invalid Command\n", addr)


    def run(self) : #the running function
        while True :
            try :
                msg, addr = self.serverSocket.recvfrom(1024)
                msg = msg.decode("utf-8").strip()
                cmds = msg.split(' ')
                if len(cmds) == 1 : # protected commands case
                    semi = msg.find(';')
                    if semi != -1 : #if we found the semicolon
                        #print (msg)
                        if msg[:semi] in self.tokens : #if its a valid token
                            self.processProtectedCommands(msg[semi+1:], addr)
                        else :
                            self.serverSocket.sendto(b"Bad Token\n", addr)
                    else :
                            self.serverSocket.sendto(b"Bad Command\n", addr)
                elif len(cmds) == 2 :
                    if cmds[0] in self.open_cmds : #if its AUTH or LOGOUT
                        self.processOpenCommands(msg, addr)
                    else :
                        self.serverSocket.sendto(b"Authenticate First\n", addr)
                else :
                    # otherwise bad command
                    self.serverSocket.sendto(b"Bad Command\n", addr)

            except IOError as e :
                if e.errno == errno.EWOULDBLOCK :
                    #do nothing
                    pass
                else :
                    #do nothing for now
                    pass
                msg = ""

            # Fixes for Uncaught Exception vuln
            except UnicodeDecodeError as e:
                # Not valid UTF-8, so it can't be a command: ignore it.
                print("SmartNetworkThermometer: ignored a message that is not valid UTF-8")
            except Exception as e :
                # Any other unexpected error
                print(f"SmartNetworkThermometer: ignored a message that caused {e}")

            self.updateTemperature()
            time.sleep(self.updatePeriod)


class SimpleClient :
    def __init__(self, therm1, therm2) :
        self.fig, self.ax = plt.subplots()
        now = time.time()
        self.lastTime = now
        self.times = [time.strftime("%H:%M:%S", time.localtime(now-i)) for i in range(30, 0, -1)]
        self.infTemps = [0]*30
        self.incTemps = [0]*30
        self.infLn, = plt.plot(range(30), self.infTemps, label="Infant Temperature")
        self.incLn, = plt.plot(range(30), self.incTemps, label="Incubator Temperature")
        plt.xticks(range(30), self.times, rotation=45)
        plt.ylim((20,50))
        plt.legend(handles=[self.infLn, self.incLn])
        self.infTherm = therm1
        self.incTherm = therm2

        self.ani = animation.FuncAnimation(self.fig, self.updateInfTemp, interval=500)
        self.ani2 = animation.FuncAnimation(self.fig, self.updateIncTemp, interval=500)

    def updateTime(self) :
        now = time.time()
        if math.floor(now) > math.floor(self.lastTime) :
            t = time.strftime("%H:%M:%S", time.localtime(now))
            self.times.append(t)
            #last 30 seconds of of data
            self.times = self.times[-30:]
            self.lastTime = now
            plt.xticks(range(30), self.times,rotation = 45)
            plt.title(time.strftime("%A, %Y-%m-%d", time.localtime(now)))


    def updateInfTemp(self, frame) :
        self.updateTime()
        self.infTemps.append(self.infTherm.getTemperature()-273)
        #self.infTemps.append(self.infTemps[-1] + 1)
        self.infTemps = self.infTemps[-30:]
        self.infLn.set_data(range(30), self.infTemps)
        return self.infLn,

    def updateIncTemp(self, frame) :
        self.updateTime()
        self.incTemps.append(self.incTherm.getTemperature()-273)
        #self.incTemps.append(self.incTemps[-1] + 1)
        self.incTemps = self.incTemps[-30:]
        self.incLn.set_data(range(30), self.incTemps)
        return self.incLn,

if __name__ == "__main__":
    UPDATE_PERIOD = .05 #in seconds
    SIMULATION_STEP = .1 #in seconds

    #create a new instance of IncubatorSimulator
    bob = infinc.Human(mass = 8, length = 1.68, temperature = 36 + 273)
    #bobThermo = infinc.SmartThermometer(bob, UPDATE_PERIOD)
    bobThermo = SmartNetworkThermometer(bob, UPDATE_PERIOD, 23456)
    bobThermo.start() #start the thread

    inc = infinc.Incubator(width = 1, depth=1, height = 1, temperature = 37 + 273, roomTemperature = 20 + 273)
    #incThermo = infinc.SmartNetworkThermometer(inc, UPDATE_PERIOD)
    incThermo = SmartNetworkThermometer(inc, UPDATE_PERIOD, 23457)
    incThermo.start() #start the thread

    incHeater = infinc.SmartHeater(powerOutput = 1500, setTemperature = 45 + 273, thermometer = incThermo, updatePeriod = UPDATE_PERIOD)
    inc.setHeater(incHeater)
    incHeater.start() #start the thread

    sim = infinc.Simulator(infant = bob, incubator = inc, roomTemp = 20 + 273, timeStep = SIMULATION_STEP, sleepTime = SIMULATION_STEP / 10)

    sim.start()

    sc = SimpleClient(bobThermo, incThermo)

    plt.grid()
    plt.show()

