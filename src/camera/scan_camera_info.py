from onvif import ONVIFCamera
from zeep.exceptions import Fault
from requests.exceptions import RequestException

def get_camera_info(ip, port=80, user='admin', password='888888'):
    try:
        print(f"📡 Conectando a la cámara ONVIF en {ip}:{port}...")
        cam = ONVIFCamera(ip, port, user, password)

        # Obtener servicios
        device_info = cam.devicemgmt.GetDeviceInformation()
        print("\n📷 Información del dispositivo:")
        print(f"  Marca      : {device_info.Manufacturer}")
        print(f"  Modelo     : {device_info.Model}")
        print(f"  Firmware   : {device_info.FirmwareVersion}")
        print(f"  Serial     : {device_info.SerialNumber}")
        print(f"  Hardware ID: {device_info.HardwareId}")

        # Obtener perfiles de video (resoluciones)
        media_service = cam.create_media_service()
        profiles = media_service.GetProfiles()
        print("\n🎥 Perfiles de video:")
        for profile in profiles:
            enc = profile.VideoEncoderConfiguration
            print(f"  Perfil: {profile.Name}")
            print(f"    Resolución: {enc.Resolution.Width}x{enc.Resolution.Height}")
            print(f"    Codec     : {enc.Encoding}")
            print(f"    Bitrate   : {enc.BitrateLimit} kbps")
            print("")

    except Fault as fault:
        print(f"❌ Error ONVIF: {fault}")
    except RequestException as e:
        print(f"❌ Error de red: {e}")
    except Exception as e:
        print(f"❌ Error inesperado: {e}")

if __name__ == "__main__":
    # Ajusta estos valores según tu red
    ip = '192.168.100.119'
    port = 80
    user = 'admin'
    password = '888888'

    get_camera_info(ip, port, user, password)
