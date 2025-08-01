import socket
from concurrent.futures import ThreadPoolExecutor

def scan_ip(ip, port=554, timeout=0.5):
    """
    Verifica si el puerto RTSP (554) está abierto en una IP específica.
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect((ip, port))
            return ip
    except:
        return None

def scan_subnet(subnet='192.168.100.', start=1, end=254, max_threads=100):
    """
    Escanea una subred para detectar dispositivos con puerto RTSP abierto.
    """
    print(f"🔍 Escaneando red {subnet}0/24 para cámaras con RTSP (puerto 554)...\n")
    found = []

    with ThreadPoolExecutor(max_workers=max_threads) as executor:
        ips = [f"{subnet}{i}" for i in range(start, end+1)]
        results = executor.map(scan_ip, ips)

    for ip in results:
        if ip:
            print(f"📷 Posible cámara IP encontrada en: {ip}")
            found.append(ip)

    if not found:
        print("❌ No se encontraron cámaras con RTSP activo.")
    else:
        print(f"\n✅ Total detectadas: {len(found)}")

    return found

if __name__ == "__main__":
    # Cambia la subred a la que corresponde tu red local
    scan_subnet('192.168.100.')
