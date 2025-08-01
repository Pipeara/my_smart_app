def get_rtsp_url(ip, username='', password='', port=554, stream_path='stream1'):
    """
    Construye la URL RTSP para la cámara SRCAM SP007.

    Parámetros:
    - ip: Dirección IP de la cámara (string)
    - username: Usuario para autenticación (opcional)
    - password: Contraseña para autenticación (opcional)
    - port: Puerto RTSP (default 554)
    - stream_path: ruta del stream (default 'stream1')

    Retorna:
    - URL RTSP como string
    """

    if username and password:
        return f"rtsp://{username}:{password}@{ip}:{port}/{stream_path}"
    else:
        return f"rtsp://{ip}:{port}/{stream_path}"


# Ejemplo de uso:
if __name__ == "__main__":
    ip = "192.168.1.100"  # Cambia por la IP de tu cámara
    username = "admin"    # Cambia por usuario si aplica
    password = "admin"    # Cambia por contraseña si aplica

    rtsp_url = get_rtsp_url(ip, username, password)
    print("URL RTSP de la cámara SRCAM SP007:")
    print(rtsp_url)
