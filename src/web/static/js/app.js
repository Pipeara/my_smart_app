// src/web/static/js/app.js

document.addEventListener('DOMContentLoaded', () => {
    const cameraGrid = document.getElementById('cameraGrid');
    const addCameraForm = document.getElementById('addCameraForm');
    const addCameraStatus = document.getElementById('addCameraStatus');

    // Función para obtener y mostrar las cámaras
    async function fetchAndDisplayCameras() {
        try {
            const response = await fetch('/api/cameras');
            const cameras = await response.json();

            cameraGrid.innerHTML = ''; // Limpiar la cuadrícula existente

            if (cameras.length === 0) {
                cameraGrid.innerHTML = `
                    <div class="bg-white p-6 rounded-lg shadow-md border border-gray-200 text-center text-gray-500 md:col-span-full">
                        No hay cámaras configuradas. Añade una usando el formulario de arriba.
                    </div>
                `;
                return;
            }

            cameras.forEach(camera => {
                const cameraCard = document.createElement('div');
                cameraCard.className = 'camera-card';
                cameraCard.innerHTML = `
                    <div class="p-4 bg-gray-50 border-b border-gray-200">
                        <h3 class="text-lg font-semibold text-gray-900">${camera.name}</h3>
                        <p class="text-sm text-gray-600">ID: ${camera.identifier}</p>
                    </div>
                    <div class="camera-video-container">
                        <img src="${camera.stream_url}" alt="Stream de ${camera.name}" class="camera-video-stream">
                        <span class="camera-status ${camera.connected ? 'status-connected' : 'status-disconnected'}">
                            ${camera.connected ? 'En vivo' : 'Desconectado'}
                        </span>
                    </div>
                    <div class="p-4 flex flex-col items-center justify-between flex-grow">
                        <p class="text-sm text-gray-700 mb-2">Resolución: ${camera.resolution[0]}x${camera.resolution[1]} @ ${camera.fps} FPS</p>
                        <div class="flex space-x-2 mt-auto w-full justify-center">
                            <button data-identifier="${camera.identifier}" data-action="start"
                                class="flex-1 bg-green-500 hover:bg-green-600 text-white text-sm font-bold py-2 px-3 rounded-md transition duration-200">
                                Iniciar
                            </button>
                            <button data-identifier="${camera.identifier}" data-action="stop"
                                class="flex-1 bg-yellow-500 hover:bg-yellow-600 text-white text-sm font-bold py-2 px-3 rounded-md transition duration-200">
                                Detener
                            </button>
                            <button data-identifier="${camera.identifier}" data-action="delete"
                                class="flex-1 bg-red-500 hover:bg-red-600 text-white text-sm font-bold py-2 px-3 rounded-md transition duration-200">
                                Eliminar
                            </button>
                        </div>
                    </div>
                `;
                cameraGrid.appendChild(cameraCard);

                // Manejar errores de carga de la imagen del stream
                const imgElement = cameraCard.querySelector('.camera-video-stream');
                const statusSpan = cameraCard.querySelector('.camera-status');
                imgElement.onerror = () => {
                    statusSpan.textContent = 'Error de Stream';
                    statusSpan.className = 'camera-status status-disconnected';
                    imgElement.src = 'https://placehold.co/640x360/cccccc/333333?text=Stream+No+Disponible'; // Placeholder
                };
            });
        } catch (error) {
            console.error('Error al obtener la lista de cámaras:', error);
            cameraGrid.innerHTML = `
                <div class="bg-red-100 p-6 rounded-lg shadow-md border border-red-200 text-red-700 text-center md:col-span-full">
                    Error al cargar las cámaras: ${error.message}. Asegúrate de que el backend esté funcionando.
                </div>
            `;
        }
    }

    // Manejar el envío del formulario para añadir una cámara
    addCameraForm.addEventListener('submit', async (event) => {
        event.preventDefault();
        addCameraStatus.textContent = 'Añadiendo cámara...';
        addCameraStatus.className = 'mt-4 text-center font-medium text-blue-600';

        const formData = new FormData(addCameraForm);
        const cameraData = {};
        formData.forEach((value, key) => {
            if (key === 'port' || key === 'width' || key === 'height' || key === 'fps') {
                cameraData[key] = parseInt(value);
            } else if (key === 'input_args') {
                cameraData[key] = value.split(',').map(arg => arg.trim()).filter(arg => arg);
            } else {
                cameraData[key] = value === '' ? null : value;
            }
        });

        // Asegurarse de que el protocolo sea correcto para FFmpeg
        if (cameraData.protocol === 'v4l2' || cameraData.protocol === 'dshow' || cameraData.protocol === 'avfoundation') {
            // Para webcam, el host es el dispositivo, no una IP/URL
            // Y los input_args son cruciales
            // El 'protocol' en la configuración de la cámara se mapea a un argumento de FFmpeg
            // El `stream.py` ya maneja esto en `_build_ffmpeg_command`
            // Solo necesitamos asegurarnos de que el `host` no sea una URL completa aquí
        }


        try {
            const response = await fetch('/api/cameras/add', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(cameraData),
            });

            const result = await response.json();

            if (response.ok) {
                addCameraStatus.textContent = `Cámara añadida: ${result.message}`;
                addCameraStatus.className = 'mt-4 text-center font-medium text-green-600';
                addCameraForm.reset(); // Limpiar formulario
                await fetchAndDisplayCameras(); // Actualizar la lista de cámaras
            } else {
                addCameraStatus.textContent = `Error: ${result.detail || 'Error desconocido'}`;
                addCameraStatus.className = 'mt-4 text-center font-medium text-red-600';
            }
        } catch (error) {
            console.error('Error al añadir cámara:', error);
            addCameraStatus.textContent = `Error de red: ${error.message}`;
            addCameraStatus.className = 'mt-4 text-center font-medium text-red-600';
        }
    });

    // Manejar clics en los botones de las tarjetas de cámara (Iniciar/Detener/Eliminar)
    cameraGrid.addEventListener('click', async (event) => {
        const button = event.target.closest('button');
        if (!button) return;

        const identifier = button.dataset.identifier;
        const action = button.dataset.action;

        if (!identifier || !action) return;

        let url = '';
        let method = 'POST';

        if (action === 'start') {
            url = `/api/cameras/${identifier}/start`;
        } else if (action === 'stop') {
            url = `/api/cameras/${identifier}/stop`;
        } else if (action === 'delete') {
            url = `/api/cameras/${identifier}`;
            method = 'DELETE';
            if (!confirm(`¿Estás seguro de que quieres eliminar la cámara '${identifier}'?`)) {
                return;
            }
        } else {
            return;
        }

        try {
            const response = await fetch(url, { method: method });
            const result = await response.json();

            if (response.ok) {
                alert(result.message);
                await fetchAndDisplayCameras(); // Actualizar la lista de cámaras
            } else {
                alert(`Error: ${result.detail || 'Error desconocido'}`);
            }
        } catch (error) {
            console.error(`Error al realizar acción '${action}' para cámara '${identifier}':`, error);
            alert(`Error de red al realizar la acción: ${error.message}`);
        }
    });

    // Cargar las cámaras al inicio
    fetchAndDisplayCameras();

    // Opcional: Refrescar la lista de cámaras periódicamente para actualizar el estado
    // setInterval(fetchAndDisplayCameras, 5000); // Cada 5 segundos
});
