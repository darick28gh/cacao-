// Configuración del frontend. Cambie la dirección del backend aquí (sin tocar app.js) al publicar en otro servidor.
// Para una prueba puntual también sirve ?api=http://host:puerto en la dirección de la página, que tiene prioridad.
// En esta computadora se usa el servicio local; en la web publicada, el de Render.
window.CACAO_API_PUBLICA = "https://muyusmart-api.onrender.com"; // servicio publicado en Render
window.CACAO_API = ["localhost", "127.0.0.1"].includes(location.hostname) ? "http://127.0.0.1:8800" : window.CACAO_API_PUBLICA;
