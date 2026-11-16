document.addEventListener("DOMContentLoaded", function () {
  // Element references.
  const loginScreen = document.getElementById("login-screen");
  const mainInterface = document.getElementById("main-interface");
  const imapUserInput = document.getElementById("username");
  const imapPassInput = document.getElementById("password");
  const loginBtn = document.getElementById("login-btn");
  const loginError = document.getElementById("login-error");

  const detectBtn = document.getElementById("detect-btn");
  const resultsBody = document.getElementById("results-body");
  const historyBtn = document.getElementById("history-btn");
  const historyPanel = document.getElementById("history-panel");
  const historyList = document.getElementById("history-list");

  const logoutBtn = document.getElementById("logout-btn");
  const darkModeToggle = document.getElementById("dark-mode-toggle");
  const loader = document.getElementById("loader");

  let batchResults = [];
  let detectionHistory = JSON.parse(localStorage.getItem("detectionHistory")) || [];

  // Ensure history is kept up to 15 predictions.
  if (detectionHistory.length > 15) {
    detectionHistory = detectionHistory.slice(0, 15);
    localStorage.setItem("detectionHistory", JSON.stringify(detectionHistory));
  }

  // Check login status.
  if (localStorage.getItem("loggedIn") === "true") {
    loginScreen.style.display = "none";
    mainInterface.style.display = "block";
  }

  function handleLogin() {
    const imapUsername = imapUserInput.value.trim();
    const imapPassword = imapPassInput.value.trim();
    if (imapUsername && imapPassword) {
      localStorage.setItem("loggedIn", "true");
      localStorage.setItem("imapUsername", imapUsername);
      localStorage.setItem("imapPassword", imapPassword);
      loginScreen.style.display = "none";
      mainInterface.style.display = "block";
    } else {
      loginError.textContent = "Please enter both IMAP username and password!";
    }
  }

  loginBtn.addEventListener("click", handleLogin);
  imapUserInput.addEventListener("keypress", (e) => { if (e.key === "Enter") imapPassInput.focus(); });
  imapPassInput.addEventListener("keypress", (e) => { if (e.key === "Enter") handleLogin(); });

  logoutBtn.addEventListener("click", function () {
    localStorage.removeItem("loggedIn");
    localStorage.removeItem("imapUsername");
    localStorage.removeItem("imapPassword");
    location.reload();
  });

  if (localStorage.getItem("darkMode") === "enabled") {
    document.body.classList.add("dark-mode");
  }
  darkModeToggle.addEventListener("click", () => {
    document.body.classList.toggle("dark-mode");
    if (document.body.classList.contains("dark-mode")) {
      localStorage.setItem("darkMode", "enabled");
    } else {
      localStorage.removeItem("darkMode");
    }
  });

  // Loader functions.
  function showLoader() {
    loader.classList.remove("hidden");
  }
  function hideLoader() {
    loader.classList.add("hidden");
  }

  // Detect Batch: fetch results from the backend.
  detectBtn.addEventListener("click", function () {
    const imapUsername = localStorage.getItem("imapUsername");
    const imapPassword = localStorage.getItem("imapPassword");
    showLoader();
    fetch("http://localhost:5001/predict_batch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ imap_username: imapUsername, imap_password: imapPassword })
    })
      .then(response => response.json())
      .then(data => {
        hideLoader();
        if (data.error) {
          alert(`Error: ${data.error}`);
          return;
        }
        batchResults = data.results;
        updateResultsTable();
        // Merge new results at front and keep up to 15 in history.
        detectionHistory = batchResults.concat(detectionHistory);
        detectionHistory = detectionHistory.slice(0, 15);
        localStorage.setItem("detectionHistory", JSON.stringify(detectionHistory));
        updateHistory();
      })
      .catch(error => {
        hideLoader();
        console.error("Error:", error);
        alert("Error fetching detection");
      });
  });

  // Update the results table.
  function updateResultsTable() {
    resultsBody.innerHTML = "";
    batchResults.forEach((result, index) => {
      const tr = document.createElement("tr");
      let actionCell = "";
      // For emails predicted as SPAM and auto moved, show "Moved".
      if (result.Prediction === "SPAM" && result.auto_moved) {
        actionCell = "Moved";
      } else {
        // For HAM (or non-auto moved emails), show a "Move Spam" button.
        actionCell = `<button class="move-btn" data-email-id="${result.Email_ID}">Move Spam</button>`;
      }
      tr.innerHTML = `<td>${index + 1}</td>
                      <td>${result.Prediction}</td>
                      <td>${actionCell}</td>`;
      resultsBody.appendChild(tr);
    });
    document.querySelectorAll(".move-btn").forEach(btn => {
      btn.addEventListener("click", function () {
        const emailId = this.getAttribute("data-email-id");
        moveEmail(emailId);
      });
    });
  }

  // Move email to spam manually.
  function moveEmail(emailId) {
    const imapUsername = localStorage.getItem("imapUsername");
    const imapPassword = localStorage.getItem("imapPassword");
    showLoader();
    fetch("http://localhost:5001/move_email", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ imap_username: imapUsername, imap_password: imapPassword, email_id: emailId })
    })
      .then(response => response.json())
      .then(data => {
        hideLoader();
        if (data.error) {
          alert(`Error: ${data.error}`);
        } else {
          alert(data.status);
          // Remove moved email from batchResults and update table.
          batchResults = batchResults.filter(result => result.Email_ID !== emailId);
          updateResultsTable();
        }
      })
      .catch(error => {
        hideLoader();
        console.error("Error:", error);
        alert("Error moving email.");
      });
  }

  // Update detection history (static, non-interactive).
  function updateHistory() {
    historyList.innerHTML = "";
    detectionHistory.forEach((item, index) => {
      const li = document.createElement("li");
      const subject = item.Headers && item.Headers.Subject ? item.Headers.Subject : item.Body.substring(0, 50);
      li.innerHTML = `<strong>${item.Prediction}</strong> - <small>${subject}</small>`;
      historyList.appendChild(li);
    });
  }

  historyBtn.addEventListener("click", () => historyPanel.classList.toggle("hidden"));

  updateHistory();
});
