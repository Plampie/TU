# -*- coding: utf-8 -*-
"""
Курсова работа по КМЗИ - RSA криптосистема

Не се използва никаква библиотека с алгоритъма RSA. От стандартната
библиотека се ползват само:
    secrets - криптографски сигурни случайни числа
    time    - измерване на време

"""

import secrets
import sys
import time

# Малки прости числа
SMALL_PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47,
                53, 59, 61, 67, 71, 73, 79, 83, 89, 97]


# Помощни функции за извеждане
def say(verbose, text=""):
    """Отпечатва текст само ако е включен подробният режим."""
    if verbose:
        print(text)


def title(verbose, text):
    say(verbose, "\n" + "=" * 70)
    say(verbose, text)
    say(verbose, "=" * 70)


def short(x):
    """Съкращава много дълги числа, за да се четат таблиците."""
    s = str(x)
    if len(s) <= 24:
        return s
    return f"{s[:10]}...{s[-10:]} ({len(s)} digits)"


# 1. Бързо степенуване по модул (square-and-multiply)
# ----------------------------------------------------------------------
def mod_pow(base, exp, mod, verbose=False):
    """Изчислява (base ** exp) mod mod, без да построява огромното число."""
    bits = bin(exp)[2:]
    say(verbose, f"  Computing {short(base)}^{short(exp)} mod {short(mod)}")
    say(verbose, f"  Exponent in binary ({len(bits)} bits): {bits}")
    say(verbose, "  Rule: for every bit we square the result; "
                 "if the bit is 1 we also multiply by the base.")
    result = 1
    base %= mod
    for i, bit in enumerate(bits, start=1):
        squared = (result * result) % mod
        if bit == "1":
            result = (squared * base) % mod
            say(verbose, f"    step {i:>4}: bit=1  square={short(squared)}"
                         f"  multiply -> {short(result)}")
        else:
            result = squared
            say(verbose, f"    step {i:>4}: bit=0  square={short(squared)}")
    say(verbose, f"  Result: {result}")
    return result


# 2. Алгоритъм на Евклид (НОД)
# ----------------------------------------------------------------------
def gcd(a, b, verbose=False):
    say(verbose, f"  Euclid: GCD({short(a)}, {short(b)})")
    while b != 0:
        q, r = divmod(a, b)
        say(verbose, f"    {short(a)} = {short(q)} * {short(b)} + {short(r)}")
        a, b = b, r
    say(verbose, f"  GCD = {a}")
    return a


# 3. Разширен алгоритъм на Евклид -> модулен обратен елемент
# ----------------------------------------------------------------------
def mod_inverse(e, phi, verbose=False):
    """Намира d такова, че (e * d) mod phi = 1."""
    say(verbose, "  Extended Euclidean algorithm.")
    say(verbose, "  On every row: remainder = t * e (mod φ)")
    say(verbose, "  Initial rows: (remainder=φ, t=0) and (remainder=e, t=1)")
    old_r, r = phi, e
    old_t, t = 0, 1
    step = 1
    while r != 0:
        q = old_r // r
        new_r = old_r - q * r
        new_t = old_t - q * t
        say(verbose, f"    step {step:>3}: q={short(q)}  "
                     f"remainder={short(new_r)}  t={short(new_t)}")
        old_r, r = r, new_r
        old_t, t = t, new_t
        step += 1
    if old_r != 1:
        raise ValueError("No inverse exists: GCD(e, φ) is not 1.")
    d = old_t % phi
    say(verbose, f"  Last non-zero remainder = 1, matching t = {short(old_t)}")
    say(verbose, f"  d = t mod φ = {d}")
    return d


# 4. Тест за простота на Милър-Рабин
# ----------------------------------------------------------------------
def is_prime(n, rounds=20, verbose=False):
    if n < 2:
        say(verbose, f"  {n} < 2, therefore not prime.")
        return False
    for p in SMALL_PRIMES:
        if n == p:
            say(verbose, f"  {n} is in the list of small primes.")
            return True
        if n % p == 0:
            say(verbose, f"  {short(n)} is divisible by {p} -> composite.")
            return False

    # Записваме n - 1 = 2^s * r, където r е нечетно
    s, r = 0, n - 1
    while r % 2 == 0:
        r //= 2
        s += 1
    say(verbose, f"  Miller-Rabin for n={short(n)}: n-1 = 2^{s} * {short(r)}")

    for i in range(1, rounds + 1):
        a = secrets.randbelow(n - 3) + 2          # a в [2, n-2]
        x = mod_pow(a, r, n)
        if x == 1 or x == n - 1:
            say(verbose, f"    round {i:>2}: a={short(a)} -> x={short(x)}  passed")
            continue
        for _ in range(s - 1):
            x = (x * x) % n
            if x == n - 1:
                say(verbose, f"    round {i:>2}: a={short(a)} -> reached n-1  passed")
                break
        else:
            say(verbose, f"    round {i:>2}: a={short(a)} is a witness -> composite")
            return False
    say(verbose, f"  All {rounds} rounds passed -> n is probably prime "
                 f"(error at most 4^-{rounds}).")
    return True


# 5. Генериране на просто число с даден брой битове
# ----------------------------------------------------------------------
def generate_prime(bits, verbose=False):
    say(verbose, f"  Searching for a random prime of {bits} bits.")
    attempt = 0
    while True:
        attempt += 1
        candidate = secrets.randbits(bits)
        # Старшите два бита = 1 (за да има n пълна дължина), младшият = 1 (нечетно)
        candidate |= (1 << (bits - 1)) | (1 << (bits - 2)) | 1
        say(verbose, f"\n  Candidate #{attempt}: {candidate}")
        if is_prime(candidate, verbose=verbose):
            say(verbose, f"  >>> Prime found after {attempt} attempts: {candidate}")
            return candidate


# 6. Генериране на двойката ключове
# ----------------------------------------------------------------------
def build_keys(p, q, verbose=False, fixed_e=None, allow_small=False):
    """Построява ключовете от две дадени прости числа."""
    if p == q:
        raise ValueError("p and q must be different.")
    title(verbose, "STEP 3: Modulus n = p * q")
    n = p * q
    if not allow_small and n <= 255:
        raise ValueError("n must be > 255 to hold at least one byte (use option 7 for small numbers).")
    say(verbose, f"  n = {p} * {q}\n  n = {n}  ({n.bit_length()} bits)")
    say(verbose, "  n is public. Security comes from the difficulty of factoring n.")

    title(verbose, "STEP 4: Euler function φ(n) = (p-1) * (q-1)")
    phi = (p - 1) * (q - 1)
    say(verbose, f"  φ(n) = {p - 1} * {q - 1} = {phi}")
    say(verbose, "  φ(n) is secret: whoever knows it can compute the private key.")

    title(verbose, "STEP 5: Choosing the public exponent e")
    say(verbose, "  Condition: 1 < e < φ(n) and GCD(e, φ(n)) = 1")
    candidates = [65537, 257, 17, 5, 3]
    candidates += range(7, min(phi, 10000), 2)
    if fixed_e is not None:
        if not (1 < fixed_e < phi):
            raise ValueError(f"e must satisfy 1 < e < φ(n) ({phi}).")
        candidates = [fixed_e]
    for e in candidates:
        if e >= phi:
            continue
        say(verbose, f"\n  Trying e = {e}")
        if gcd(e, phi, verbose) == 1:
            say(verbose, f"  >>> Chosen e = {e}")
            break
        if fixed_e is not None:
            raise ValueError(f"e = {e} is not coprime with φ(n) = {phi}; choose another e.")
        say(verbose, "  GCD is not 1, trying the next one.")
    else:
        raise ValueError("No suitable e found for these p, q, and e.")

    title(verbose, "STEP 6: Private exponent d = e^(-1) mod φ(n)")
    d = mod_inverse(e, phi, verbose)
    say(verbose, f"  Check: (e * d) mod φ(n) = {(e * d) % phi}  (must be 1)")

    title(verbose, "KEYS READY")
    say(verbose, f"  Public key  (e, n) = ({e}, {n})")
    say(verbose, f"  Private key (d, n) = ({d}, {n})")
    return {"p": p, "q": q, "n": n, "phi": phi, "e": e, "d": d}


def generate_keys(prime_bits, verbose=False):
    title(verbose, "STEP 1: Generating the prime p")
    p = generate_prime(prime_bits, verbose)
    title(verbose, "STEP 2: Generating the prime q")
    q = generate_prime(prime_bits, verbose)
    while q == p:
        say(verbose, "  q equals p, generating again.")
        q = generate_prime(prime_bits, verbose)
    return build_keys(p, q, verbose)


# 7. Криптиране и декриптиране на текст
# ----------------------------------------------------------------------
def block_size(n):
    """Колко байта се побират в един блок, така че числото m да е < n."""
    return (n.bit_length() - 1) // 8


def encrypt_text(text, e, n, verbose=False):
    title(verbose, "ENCRYPTION  c = m^e mod n")
    data = text.encode("utf-8")
    k = block_size(n)
    say(verbose, f"  Plaintext: {text!r}")
    say(verbose, f"  UTF-8 bytes ({len(data)}): {list(data)}")
    say(verbose, f"  Block size: {k} bytes (so that m < n always holds)")
    blocks = []
    for i in range(0, len(data), k):
        chunk = data[i:i + k]
        m = int.from_bytes(chunk, "big")
        say(verbose, f"\n  Block {i // k + 1}: bytes {list(chunk)} -> number m = {m}")
        c = mod_pow(m, e, n, verbose)
        blocks.append(c)
    say(verbose, f"\n  Ciphertext: {blocks}")
    return {"length": len(data), "blocks": blocks}


def decrypt_text(cipher, d, n, verbose=False):
    title(verbose, "DECRYPTION  m = c^d mod n")
    k = block_size(n)
    remaining = cipher["length"]
    data = b""
    for i, c in enumerate(cipher["blocks"], start=1):
        say(verbose, f"\n  Block {i}: ciphertext block c = {c}")
        m = mod_pow(c, d, n, verbose)
        size = min(k, remaining)          # последният блок може да е по-къс
        chunk = m.to_bytes(size, "big")
        say(verbose, f"  Number m = {m} -> bytes {list(chunk)}")
        data += chunk
        remaining -= size
    text = data.decode("utf-8")
    say(verbose, f"\n  Recovered text: {text!r}")
    return text


# 8. Демонстрации и измервания
# ----------------------------------------------------------------------
def classic_example():
    """Класическият пример с малки числа, който се проверява на ръка."""
    keys = build_keys(61, 53, verbose=True, fixed_e=17)
    e, d, n = keys["e"], keys["d"], keys["n"]
    m = 65
    title(True, f"Encrypting the number m = {m}")
    c = mod_pow(m, e, n, True)
    title(True, f"Decrypting c = {c}")
    back = mod_pow(c, d, n, True)
    print(f"\nCheck: {m} -> {c} -> {back}")


def small_numbers_check():
    """Ръчно въвеждане на малки числа (p, q, e, m) за проверка на задачи на ръка."""
    print("\n--- Hand-Calculation Check (Small Numbers) ---")
    p = int(input("Enter small prime p (e.g. 3): ").strip())
    q = int(input("Enter small prime q (e.g. 11): ").strip())
    for x in (p, q):
        if not is_prime(x, verbose=True):
            raise ValueError(f"{x} is not a prime number.")

    e_input = input("Enter public exponent e (or press Enter for auto): ").strip()
    fixed_e = int(e_input) if e_input else None

    keys = build_keys(p, q, verbose=True, fixed_e=fixed_e, allow_small=True)
    e, d, n = keys["e"], keys["d"], keys["n"]

    m = int(input(f"\nEnter number m to encrypt (0 <= m < {n}): ").strip())
    if not (0 <= m < n):
        raise ValueError(f"m must be between 0 and {n - 1} (so that m < n).")

    title(True, f"Encrypting the number m = {m}")
    c = mod_pow(m, e, n, True)

    title(True, f"Decrypting c = {c}")
    back = mod_pow(c, d, n, True)

    print(f"\nCheck: m={m} -> c={c} -> decrypted m={back} (Match: {m == back})")


def benchmark(repeat=5):
    title(True, "MEASUREMENTS (steps are not printed)")
    print(f"{'n (bits)':>9} | {'keygen (s)':>12} | {'encrypt (ms)':>16} | "
          f"{'decrypt (ms)':>18}")
    for bits in (512, 1024, 2048):
        t_key = t_enc = t_dec = 0.0
        for _ in range(repeat):
            t0 = time.perf_counter()
            k = generate_keys(bits // 2)
            t1 = time.perf_counter()
            c = mod_pow(123456789, k["e"], k["n"])
            t2 = time.perf_counter()
            m = mod_pow(c, k["d"], k["n"])
            t3 = time.perf_counter()
            assert m == 123456789
            t_key += t1 - t0
            t_enc += t2 - t1
            t_dec += t3 - t2
        print(f"{bits:>9} | {t_key / repeat:>12.3f} | "
              f"{t_enc / repeat * 1000:>16.3f} | {t_dec / repeat * 1000:>18.3f}")


# 9. Меню
# ----------------------------------------------------------------------
MENU = """
------------------------- RSA DEMONSTRATION -------------------------
 1. Generate keys (random primes)
 2. Keys from manually entered p and q
 3. Encrypt a message
 4. Decrypt the last ciphertext
 5. Classic example (p=61, q=53, e=17, m=65)
 6. Performance measurement
 7. Hand-calculation check (small numbers p, q, e, m)
 0. Exit
"""


def main():
    # Кирилицата и φ да се извеждат правилно и в Windows конзола
    sys.stdout.reconfigure(encoding="utf-8")
    keys = None
    cipher = None
    while True:
        print(MENU)
        choice = input("Choice: ").strip()
        try:
            if choice == "0":
                break
            elif choice == "1":
                print("Tip: 16 bits is convenient for a demo; 1024 gives RSA-2048.")
                bits = int(input("Bits for each prime (8-2048): "))
                if not 8 <= bits <= 2048:
                    raise ValueError("The value must be between 8 and 2048.")
                keys, cipher = generate_keys(bits, verbose=True), None
            elif choice == "2":
                p = int(input("p = "))
                q = int(input("q = "))
                for x in (p, q):
                    if not is_prime(x, verbose=True):
                        raise ValueError(f"{x} is not a prime number.")
                keys, cipher = build_keys(p, q, verbose=True), None
            elif choice in ("3", "4") and keys is None:
                print("Generate keys first (choice 1 or 2).")
            elif choice == "3":
                text = input("Message: ")
                if not text:
                    raise ValueError("The message is empty.")
                cipher = encrypt_text(text, keys["e"], keys["n"], verbose=True)
            elif choice == "4" and cipher is None:
                print("Encrypt a message first (choice 3).")
            elif choice == "4":
                decrypt_text(cipher, keys["d"], keys["n"], verbose=True)
            elif choice == "5":
                classic_example()
            elif choice == "6":
                benchmark()
            elif choice == "7":
                small_numbers_check()
            else:
                print("Invalid choice.")
        except ValueError as error:
            print(f"Error: {error}")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye.")