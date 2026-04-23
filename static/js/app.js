// Spotify Music Bot JavaScript

// DOM Elements
const elements = {
  songForm: document.getElementById("songForm"),
  genreInput: document.getElementById("genre"),
  artistInput: document.getElementById("artist"),
  countInput: document.getElementById("count"),
  submitBtn: document.getElementById("submitBtn"),
  loading: document.getElementById("loading"),
  status: document.getElementById("status"),
  results: document.getElementById("results"),
  historyCount: document.getElementById("historyCount"),
  skippedCount: document.getElementById("skippedCount"),
  clearHistoryBtn: document.getElementById("clearHistoryBtn"),
  clearLearningBtn: document.getElementById("clearLearningBtn"),
  testModeToggle: document.getElementById("testModeToggle"),
  testModeInfo: document.getElementById("testModeInfo"),
  settingsBtn: document.getElementById("settingsBtn"),
  settingsPanel: document.getElementById("settingsPanel"),
  clientId: document.getElementById("clientId"),
  clientSecret: document.getElementById("clientSecret"),
  redirectUri: document.getElementById("redirectUri"),
  saveSettings: document.getElementById("saveSettings"),
  resetSettings: document.getElementById("resetSettings"),
  ollamaModelSelect: document.getElementById("ollamaModelSelect"),
  modelStatus: document.getElementById("modelStatus"),
};

// State
let currentResults = [];

// Initialize
document.addEventListener("DOMContentLoaded", function () {
  initializeApp();
});

function initializeApp() {
  checkDevices();
  updateHistoryCount();
  updateLearningInfo();
  checkTestMode();
  loadOllamaModels();
  setupEventListeners();
}

function setupEventListeners() {
  // Form submission
  elements.songForm.addEventListener("submit", handleSongSubmit);

  // Skip buttons (added dynamically)
  document.addEventListener("click", function (e) {
    if (e.target.classList.contains("skip-btn")) {
      const songInfo = e.target.dataset.song;
      const trackUri = e.target.dataset.trackUri;
      skipSong(songInfo, trackUri);
    }
  });

  // Clear buttons
  elements.clearHistoryBtn.addEventListener("click", handleClearHistory);
  elements.clearLearningBtn.addEventListener("click", handleClearLearning);

  // Test mode toggle
  elements.testModeToggle.addEventListener("change", function (e) {
    toggleTestMode(e.target.checked);
  });

  // Settings
  elements.settingsBtn.addEventListener("click", toggleSettingsPanel);
  elements.saveSettings.addEventListener("click", handleSaveSettings);
  elements.resetSettings.addEventListener("click", handleResetSettings);

  // Ollama model selection
  elements.ollamaModelSelect.addEventListener("change", handleModelChange);
}

// API Functions
async function checkDevices() {
  try {
    const response = await fetch("/api/devices");
    const data = await response.json();

    const deviceStatus = document.getElementById("deviceStatus");
    const devicesSpan = document.getElementById("devices");

    if (data.success) {
      devicesSpan.textContent = data.devices.join(", ");
      deviceStatus.style.background = "rgba(29, 185, 84, 0.2)";
      deviceStatus.style.border = "1px solid #1db954";
    } else {
      devicesSpan.textContent = data.error;
      deviceStatus.style.background = "rgba(220, 53, 69, 0.2)";
      deviceStatus.style.border = "1px solid #dc3545";
    }
  } catch (error) {
    console.error("Fehler beim Abrufen der Geräte:", error);
    document.getElementById("devices").textContent = "Fehler: " + error.message;
  }
}

async function updateHistoryCount() {
  try {
    const response = await fetch("/api/history");
    const data = await response.json();
    elements.historyCount.textContent = data.count;
  } catch (error) {
    console.error("Fehler beim Abrufen der History:", error);
  }
}

async function updateLearningInfo() {
  try {
    const response = await fetch("/api/preferences");
    const data = await response.json();
    elements.skippedCount.textContent = data.skipped_count;
  } catch (error) {
    console.error("Fehler beim Abrufen der Learning Info:", error);
  }
}

async function checkTestMode() {
  try {
    const response = await fetch("/api/testmode");
    const data = await response.json();
    elements.testModeToggle.checked = data.test_mode;
    if (data.test_mode) {
      elements.testModeInfo.style.display = "block";
    } else {
      elements.testModeInfo.style.display = "none";
    }
  } catch (error) {
    console.error("Fehler beim Abrufen des Test Modes:", error);
  }
}

async function toggleTestMode(enabled) {
  try {
    const response = await fetch("/api/testmode", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ test_mode: enabled }),
    });

    const data = await response.json();
    if (data.test_mode) {
      elements.testModeInfo.style.display = "block";
    } else {
      elements.testModeInfo.style.display = "none";
    }
  } catch (error) {
    console.error("Fehler beim Umschalten des Test Modes:", error);
  }
}

// Song Management
async function handleSongSubmit(e) {
  e.preventDefault();

  const genre = elements.genreInput.value.trim();
  const artist = elements.artistInput.value.trim();
  const count = parseInt(elements.countInput.value) || 3;

  if (!genre) {
    showStatus("Bitte gib ein Genre ein", "error");
    return;
  }

  // UI State
  elements.submitBtn.disabled = true;
  elements.loading.style.display = "block";
  elements.status.style.display = "none";
  elements.results.innerHTML = "";

  try {
    const response = await fetch("/api/add_songs", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ genre, artist: artist || null, count }),
    });

    const data = await response.json();

    if (data.success) {
      let statusMessage = `${data.added} von ${data.total} Songs hinzugefügt`;
      if (data.skipped > 0) {
        statusMessage += `, ${data.skipped} übersprungen`;
      }
      showStatus(statusMessage, "success");
      displayResults(data.results);
      updateHistoryCount();
    } else {
      showStatus("Fehler: " + data.error, "error");
    }
  } catch (error) {
    showStatus("Fehler: " + error.message, "error");
  } finally {
    elements.submitBtn.disabled = false;
    elements.loading.style.display = "none";
  }
}

function displayResults(results) {
  const resultsDiv = elements.results;
  resultsDiv.innerHTML = "<h3>Ergebnisse:</h3>";

  results.forEach((result) => {
    const item = document.createElement("div");
    item.className = "result-item " + result.status;

    let content = "";
    if (result.status === "success") {
      content = " Hinzugefügt: " + result.song;
    } else if (result.status === "skipped") {
      const reason = result.reason || "history";
      if (reason === "history") {
        content = " Übersprungen (bereits hinzugefügt): " + result.song;
      } else if (reason === "avoided_artist") {
        content = " Übersprungen (vermiedener Künstler): " + result.song;
      }
    } else {
      content = " Nicht gefunden: " + result.song;
    }

    item.textContent = content;

    // Add skip button for successful songs
    if (result.status === "success") {
      const skipBtn = createSkipButton(result.song, result.track_uri);
      item.appendChild(skipBtn);
    }

    resultsDiv.appendChild(item);
  });
}

function createSkipButton(songInfo, trackUri) {
  const skipContainer = document.createElement("div");
  skipContainer.style.display = "flex";
  skipContainer.style.gap = "5px";
  skipContainer.style.marginLeft = "10px";

  // Skip song only button
  const skipSongBtn = document.createElement("button");
  skipSongBtn.className = "skip-btn skip-song-btn";
  skipSongBtn.textContent = " Song";
  skipSongBtn.title = "Nur diesen Song überspringen";
  skipSongBtn.dataset.song = songInfo;
  skipSongBtn.dataset.trackUri = trackUri;
  skipSongBtn.dataset.skipType = "song";

  // Skip artist button
  const skipArtistBtn = document.createElement("button");
  skipArtistBtn.className = "skip-btn skip-artist-btn";
  skipArtistBtn.textContent = " Künstler";
  skipArtistBtn.title = "Künstler permanent blockieren";
  skipArtistBtn.dataset.song = songInfo;
  skipArtistBtn.dataset.trackUri = trackUri;
  skipArtistBtn.dataset.skipType = "artist";

  skipSongBtn.addEventListener("click", function () {
    skipSong(songInfo, trackUri, "song");
  });

  skipArtistBtn.addEventListener("click", function () {
    skipSong(songInfo, trackUri, "artist");
  });

  skipContainer.appendChild(skipSongBtn);
  skipContainer.appendChild(skipArtistBtn);

  return skipContainer;
}

async function skipSong(songInfo, trackUri, skipType = "artist") {
  try {
    // Extract artist from song info
    const parts = songInfo.split(" - ");
    const artist = parts.length > 1 ? parts[0] : "";

    const response = await fetch("/api/preferences/skip", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        song: songInfo,
        artist: artist,
        track_uri: trackUri,
        skip_type: skipType,
        remove_from_queue: false, // Always false - just learn without removing
      }),
    });

    const data = await response.json();
    if (data.success) {
      if (skipType === "artist") {
        showStatus(`Künstler ${artist} blockiert`, "success");
      } else {
        showStatus("Song übersprungen", "success");
      }
      updateLearningInfo();
    } else {
      showStatus("Fehler: " + data.error, "error");
    }
  } catch (error) {
    showStatus("Fehler: " + error.message, "error");
  }
}

// History Management
async function handleClearHistory() {
  if (
    confirm(
      "Bist du sicher, dass du die gesamte Song History löschen möchtest?",
    )
  ) {
    try {
      const response = await fetch("/api/history", {
        method: "DELETE",
      });

      const data = await response.json();
      if (data.success) {
        showStatus(data.message || "Song History gelöscht!", "success");
        updateHistoryCount();
      } else {
        showStatus("Fehler: " + data.error, "error");
      }
    } catch (error) {
      showStatus("Fehler: " + error.message, "error");
    }
  }
}

async function handleClearLearning() {
  if (
    confirm("Bist du sicher, dass du alle Lern-Daten zurücksetzen möchtest?")
  ) {
    try {
      const response = await fetch("/api/preferences", {
        method: "DELETE",
      });

      const data = await response.json();
      if (data.success) {
        showStatus(data.message || "Lern-Daten zurückgesetzt!", "success");
        updateLearningInfo();
      } else {
        showStatus("Fehler: " + data.error, "error");
      }
    } catch (error) {
      showStatus("Fehler: " + error.message, "error");
    }
  }
}

// Settings Management
function toggleSettingsPanel() {
  const panel = elements.settingsPanel;
  if (panel.style.display === "none") {
    panel.style.display = "block";
    loadSpotifyCredentials();
  } else {
    panel.style.display = "none";
  }
}

async function loadSpotifyCredentials() {
  try {
    const response = await fetch("/api/spotify/credentials");
    const data = await response.json();
    elements.clientId.value = data.client_id;
    elements.clientSecret.value = data.client_secret;
    elements.redirectUri.value = data.redirect_uri;

    updateSettingsUI(data.has_file);
  } catch (error) {
    console.error("Fehler beim Laden der Spotify Credentials:", error);
  }
}

function updateSettingsUI(hasFile) {
  const saveBtn = elements.saveSettings;
  const resetBtn = elements.resetSettings;
  const fileStatus = document.getElementById("fileStatus");
  const fileStatusText = document.getElementById("fileStatusText");

  if (hasFile) {
    saveBtn.textContent = "Aktualisieren";
    resetBtn.style.display = "block";
    fileStatus.classList.add("has-file");
    fileStatusText.textContent = " Gespeicherte Credentials gefunden";
  } else {
    saveBtn.textContent = "Speichern";
    resetBtn.style.display = "none";
    fileStatus.classList.remove("has-file");
    fileStatusText.textContent = "Keine gespeicherten Credentials";
  }
}

async function handleSaveSettings() {
  const clientId = elements.clientId.value.trim();
  const clientSecret = elements.clientSecret.value.trim();
  const redirectUri = elements.redirectUri.value.trim();

  if (!clientId || !clientSecret) {
    showStatus("Client ID und Secret sind erforderlich", "error");
    return;
  }

  try {
    const response = await fetch("/api/spotify/credentials", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        client_id: clientId,
        client_secret: clientSecret,
        redirect_uri: redirectUri,
      }),
    });

    const data = await response.json();
    if (data.success) {
      showStatus(
        data.message ||
          "Spotify Credentials gespeichert! App wird neu geladen...",
        "success",
      );
      setTimeout(() => {
        window.location.reload();
      }, 2000);
    } else {
      showStatus("Fehler: " + data.error, "error");
    }
  } catch (error) {
    showStatus("Fehler: " + error.message, "error");
  }
}

async function handleResetSettings() {
  if (
    confirm(
      "Bist du sicher, dass du die Spotify Credentials zurücksetzen möchtest?",
    )
  ) {
    try {
      const response = await fetch("/api/spotify/credentials", {
        method: "DELETE",
      });

      const data = await response.json();
      if (data.success) {
        elements.clientId.value = "";
        elements.clientSecret.value = "";
        elements.redirectUri.value = "http://127.0.0.1:8080";
        showStatus(
          data.message || "Spotify Credentials zurückgesetzt!",
          "success",
        );
        updateSettingsUI(false);
      } else {
        showStatus("Fehler beim Zurücksetzen", "error");
      }
    } catch (error) {
      showStatus("Fehler: " + error.message, "error");
    }
  }
}

// Ollama Model Management
async function loadOllamaModels() {
  try {
    elements.modelStatus.textContent = "Lade...";
    elements.modelStatus.className = "model-status";

    const response = await fetch("/api/ollama/models");
    const data = await response.json();

    if (data.success) {
      // Clear existing options
      elements.ollamaModelSelect.innerHTML = "";

      // Add available models
      data.models.forEach((model) => {
        const option = document.createElement("option");
        option.value = model;
        option.textContent = model;
        if (model === data.current_model) {
          option.selected = true;
        }
        elements.ollamaModelSelect.appendChild(option);
      });

      // Show status with error message if available
      if (data.error) {
        elements.modelStatus.textContent = `Aktiv: ${data.current_model} (Fallback)`;
        elements.modelStatus.className = "model-status";
        showStatus("Ollama nicht erreichbar - zeige Standard-Modelle", "info");
      } else {
        elements.modelStatus.textContent = `Aktiv: ${data.current_model}`;
        elements.modelStatus.className = "model-status success";
      }
    } else {
      elements.ollamaModelSelect.innerHTML =
        '<option value="">Keine Modelle gefunden</option>';
      elements.modelStatus.textContent = "Fehler beim Laden";
      elements.modelStatus.className = "model-status error";
      showStatus("Fehler: " + data.error, "error");
    }
  } catch (error) {
    console.error("Fehler beim Laden der Ollama-Modelle:", error);
    elements.ollamaModelSelect.innerHTML =
      '<option value="">Verbindungsfehler</option>';
    elements.modelStatus.textContent = "Verbindungsfehler";
    elements.modelStatus.className = "model-status error";
    showStatus("Verbindungsfehler - prüfe ob Ollama läuft", "error");
  }
}

async function handleModelChange(e) {
  const selectedModel = e.target.value;

  if (!selectedModel) {
    return;
  }

  try {
    elements.modelStatus.textContent = "Wechsle...";
    elements.modelStatus.className = "model-status";

    const response = await fetch("/api/ollama/model", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ model: selectedModel }),
    });

    const data = await response.json();

    if (data.success) {
      elements.modelStatus.textContent = `Aktiv: ${selectedModel}`;
      elements.modelStatus.className = "model-status success";
      showStatus(data.message, "success");
    } else {
      elements.modelStatus.textContent = "Fehler beim Wechseln";
      elements.modelStatus.className = "model-status error";

      // Show more helpful error message
      if (data.error.includes("nicht gefunden")) {
        showStatus(
          "Modell nicht gefunden. Installiere es mit: ollama pull " +
            selectedModel,
          "error",
        );
      } else {
        showStatus("Fehler: " + data.error, "error");
      }
    }
  } catch (error) {
    console.error("Fehler beim Wechseln des Ollama-Modells:", error);
    elements.modelStatus.textContent = "Fehler beim Wechseln";
    elements.modelStatus.className = "model-status error";
    showStatus("Fehler: " + error.message, "error");
  }
}

// Utility Functions
function showStatus(message, type) {
  elements.status.textContent = message;
  elements.status.className = "status " + type;
  elements.status.style.display = "block";
}

// Export for testing
if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    initializeApp,
    checkDevices,
    updateHistoryCount,
    updateLearningInfo,
    checkTestMode,
    loadOllamaModels,
    handleModelChange,
  };
}
