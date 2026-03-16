import socket
import struct

# =======================
# Protocol constants
# =======================

MAGIC_COOKIE = 0xabcddcba

MSG_OFFER = 0x2
MSG_REQUEST = 0x3
MSG_PAYLOAD = 0x4

RESULT_NOT_OVER = 0x0
RESULT_TIE = 0x1
RESULT_LOSS = 0x2
RESULT_WIN = 0x3

UDP_PORT = 13122
TEAM_NAME = "TeamNoam"


# =======================
# Card value mapping
# =======================

def card_value(rank):
    """
    Maps card rank (1–13) to Blackjack value.
    According to assignment rules:
    Ace (1) = 11
    Face cards (10–13) = 10
    """
    if rank == 1:
        return 11
    if rank >= 10:
        return 10
    return rank


# =======================
# Payload receiver
# =======================

def receive_payload(sock):
    """
    Receives exactly one payload message (14 bytes).
    Ensures full TCP message is read before parsing.
    """
    data = b""
    while len(data) < 14:
        chunk = sock.recv(14 - len(data))
        if not chunk:
            raise ConnectionError("Server closed connection")
        data += chunk

    result = data[10]
    rank, suit = struct.unpack("!HB", data[11:14])
    return rank, suit, result


# =======================
# Decision sender
# =======================

def send_decision(sock, decision):
    """
    Sends Hit / Stand decision to the server.
    """
    packet = struct.pack(
        "!Ib5sBHB",
        MAGIC_COOKIE,
        MSG_PAYLOAD,
        decision.encode().ljust(5, b'\x00'),
        0,
        0,
        0
    )
    sock.sendall(packet)


# =======================
# User input
# =======================

def get_player_decision():
    """
    Prompts the user until a valid decision is entered.
    """
    while True:
        choice = input("Hit or Stand? ").strip().lower()
        if choice == "hit":
            return "Hittt"
        if choice == "stand":
            return "Stand"
        print("Invalid input. Please type 'Hit' or 'Stand'.")


# =======================
# TCP game session
# =======================

def send_tcp_request(server_ip, tcp_port, rounds):
    """
    Connects to the server and plays the requested number of rounds.
    """
    tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcp.connect((server_ip, tcp_port))

    # Send game request
    packet = struct.pack(
        "!IbB32s",
        MAGIC_COOKIE,
        MSG_REQUEST,
        rounds,
        TEAM_NAME.encode().ljust(32, b'\x00')
    )
    tcp.sendall(packet)

    wins = 0

    for r in range(rounds):
        print(f"\n--- Round {r+1} ---")
        player_sum = 0
        dealer_sum = 0

        # ----- Initial deal -----
        rank, suit, result = receive_payload(tcp)
        player_sum += card_value(rank)
        print(f"Player card: {rank}, sum={player_sum}")

        rank, suit, result = receive_payload(tcp)
        dealer_sum += card_value(rank)
        print(f"Dealer shows: {rank}, sum={dealer_sum}")

        rank, suit, result = receive_payload(tcp)
        player_sum += card_value(rank)
        print(f"Player card: {rank}, sum={player_sum}")

        # ----- Player turn -----
        while True:
            if player_sum >= 21:
                send_decision(tcp, "Stand")
                break

            decision = get_player_decision()
            send_decision(tcp, decision)

            if decision == "Stand":
                break

            rank, suit, result = receive_payload(tcp)
            player_sum += card_value(rank)
            print(f"Player card: {rank}, sum={player_sum}")

            if result != RESULT_NOT_OVER:
                break

        # ----- Dealer turn -----
        while True:
            rank, suit, result = receive_payload(tcp)

            # End of round
            if rank == 0 and suit == 0:
                break

            dealer_sum += card_value(rank)
            print(f"Dealer card: {rank}, sum={dealer_sum}")

            if result != RESULT_NOT_OVER:
                break

        # ----- Result -----
        if result == RESULT_WIN:
            print("You win this round!")
            wins += 1
        elif result == RESULT_LOSS:
            print("You lost this round.")
        elif result == RESULT_TIE:
            print("Round ended in a tie.")

    print(f"\nFinished playing {rounds} rounds, win rate: {wins/rounds:.2f}")
    tcp.close()


def main():
    # Ask user how many rounds to play in each TCP session
    rounds = int(input("Enter number of rounds: "))

    # Create UDP socket to listen for server offers
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    # Allow multiple clients on the same machine (important for testing)
    udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)

    # Bind to the fixed UDP port defined by the assignment
    udp.bind(("", UDP_PORT))

    print("Client started, listening for offer requests...")

    # Client runs forever until user exits manually
    while True:
        # Wait for UDP offer
        data, addr = udp.recvfrom(1024)

        # Validate offer header
        magic, msg_type = struct.unpack("!Ib", data[:5])
        if magic != MAGIC_COOKIE or msg_type != MSG_OFFER:
            continue  # Ignore invalid packets

        # Extract server connection details
        server_ip = addr[0]
        tcp_port = struct.unpack("!H", data[5:7])[0]

        print(f"Received offer from {server_ip}")

        # Start TCP game session
        send_tcp_request(server_ip, tcp_port, rounds)

        print("Finished TCP session, returning to offer listening...")

        # Ask user whether to continue or exit
        choice = input("Press Enter to continue or type 'exit' to quit: ").strip().lower()
        if choice == "exit":
            print("Client exiting.")
            break

        # Allow user to change number of rounds for next session
        rounds = int(input("Enter number of rounds: "))

if __name__ == "__main__":
    main()
