/**
 * AI IT Support Agent — Frontend Environment Configuration
 * =======================================================
 * Configure the API base URL for communication with the backend.
 * 
 * Local Development:
 *   API_BASE: "http://127.0.0.1:8000"
 * 
 * ngrok Public Tunnel Deployment:
 *   API_BASE: "https://<your-generated-tunnel-id>.ngrok-free.app"
 */

window.APP_CONFIG = {
  // To switch to ngrok backend, uncomment the line below and comment out the localhost line
  // API_BASE: "https://your-tunnel-subdomain.ngrok-free.app"
  API_BASE: "http://127.0.0.1:8000"
};
