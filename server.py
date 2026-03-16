import socket
import struct
import time
import threading
from cards import *

# =======================
# Protocol constants
# =======================

# Magic cookie to identify valid protocol messages
MAGIC_COOKIE = 0xabcddcba

# Message types
MSG_OFFER = 0x2     # UDP broadcast from server
MSG_REQUEST = 0x3   # TCP request from client
MSG_PAYLOAD = 0x4   # Game data payload

# Game results
RESULT_NOT_OVER = 0x0
RESULT_TIE = 0x1
RESULT_LOSS = 0x2
RESULT_WIN = 0x3

# Network configuration
UDP_PORT = 13122            # Fixed UDP port (per assignment)
TCP_PORT = 5000             # TCP port (advertised via offer)
SERVER_NAME = "TeamNoam"    # Team name shown in offer


# =======================
# Offer message builder
# =======================

def build_offer():
    """
    Builds a UDP offer packet according to the protocol:
    [MAGIC_COOKIE][MSG_OFFER][TCP_PORT][SERVER_NAME]
    """
    name = SERVER_NAME.encode().ljust(32, b'\x00')
    return struct.pack("!IbH32s", MAGIC_COOKIE, MSG_OFFER, TCP_PORT, name)


# =======================
# Payload sender helper
# =======================

def send_card(conn, rank, suit, result=RESULT_NOT_OVER):
    """
    Sends a single payload message to the client.
    The same function is used for:
    - Player cards
    - Dealer cards
    - Dealer hidden card
    - Dealer draw cards

    result != RESULT_NOT_OVER marks end-of-round situations.
    """
    packet = struct.pack(
        "!Ib5sBHB",
        MAGIC_COOKIE,
        MSG_PAYLOAD,
        b"-----",   # Server never sends decisions
        result,
        rank,
        suit
    )
    conn.sendall(packet)


# =======================
# Core game logic (one round)
# =======================

def run_single_round(conn):
    """
    Runs a full Blackjack round for a single client.
    Each round is fully independent and uses its own deck.
    """
    deck = Deck()
    player_sum = 0
    dealer_sum = 0

    # ----- Initial deal -----

    # Player first card
    c1 = deck.draw()
    player_sum += c1.value()
    send_card(conn, c1.rank, c1.suit)

    # Dealer first card (shown)
    d1 = deck.draw()
    dealer_sum += d1.value()
    send_card(conn, d1.rank, d1.suit)

    # Player second card
    c2 = deck.draw()
    player_sum += c2.value()
    send_card(conn, c2.rank, c2.suit)

    # Dealer second card (hidden – NOT sent yet)
    d2 = deck.draw()
    dealer_sum += d2.value()

    # ----- Player turn -----
    # Server waits for Hit / Stand decisions

    while True:
        data = conn.recv(1024)
        if not data:
            # Client disconnected
            return

        decision = data[5:10].decode().strip('\x00')

        if decision == "Stand":
            # Player ends turn
            break

        if decision == "Hittt":
            c = deck.draw()
            player_sum += c.value()

            # Player busts
            if player_sum > 21:
                send_card(conn, c.rank, c.suit, RESULT_LOSS)
                return

            send_card(conn, c.rank, c.suit)

    # ----- Dealer turn -----
    # The hidden card is sent as the first dealer card
    send_card(conn, d2.rank, d2.suit)

    while dealer_sum < 17:
        c = deck.draw()
        dealer_sum += c.value()
        send_card(conn, c.rank, c.suit)

    # ----- Decide round result -----
    if dealer_sum > 21 or player_sum > dealer_sum:
        result = RESULT_WIN
    elif dealer_sum > player_sum:
        result = RESULT_LOSS
    else:
        result = RESULT_TIE

    # ----- Final result payload -----
    # rank=0, suit=0 explicitly mark end of round
    final_packet = struct.pack(
        "!Ib5sBHB",
        MAGIC_COOKIE,
        MSG_PAYLOAD,
        b"-----",
        result,
        0,
        0
    )
    conn.sendall(final_packet)


# =======================
# Client handler (threaded)
# =======================

def handle_client(conn, addr):
    """
    Handles a single TCP client.
    Each client runs in its own thread and plays independently.
    """
    try:
        data = conn.recv(1024)
        _, _, rounds = struct.unpack("!IbB", data[:6])
        team = data[6:38].rstrip(b'\x00').decode()

        print(f"Client {team} requested {rounds} rounds")

        for i in range(rounds):
            run_single_round(conn)

    finally:
        conn.close()
        print("TCP connection closed")


# =======================
# TCP server
# =======================

def tcp_server():
    """
    Accepts TCP connections and spawns a thread per client.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("", TCP_PORT))
    s.listen()

    print(f"TCP server listening on port {TCP_PORT}")

    while True:
        conn, addr = s.accept()
        threading.Thread(
            target=handle_client,
            args=(conn, addr),
            daemon=True
        ).start()


# =======================
# UDP broadcast loop
# =======================

def udp_broadcast():
    """
    Periodically broadcasts server offers via UDP.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

    print("Server started, sending offer broadcasts...")
    while True:
        s.sendto(build_offer(), ("<broadcast>", UDP_PORT))
        time.sleep(1)


# =======================
# Program entry point
# =======================

if __name__ == "__main__":
    threading.Thread(target=tcp_server, daemon=True).start()
    udp_broadcast()
