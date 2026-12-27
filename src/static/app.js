document.addEventListener("DOMContentLoaded", () => {
  const activitiesList = document.getElementById("activities-list");
  const activitySelect = document.getElementById("activity");
  const signupForm = document.getElementById("signup-form");
  const teacherControls = document.getElementById("teacher-controls");
  const teacherRequiredMessage = document.getElementById(
    "teacher-required-message"
  );
  const authButton = document.getElementById("auth-button");
  const logoutButton = document.getElementById("logout-button");
  const loginDialog = document.getElementById("login-dialog");
  const loginForm = document.getElementById("login-form");
  const loginError = document.getElementById("login-error");
  const messageDiv = document.getElementById("message");
  let isTeacher = false;

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, (character) => {
      const entities = {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      };
      return entities[character];
    });
  }

  function showMessage(text, type) {
    messageDiv.textContent = text;
    messageDiv.className = `message ${type}`;
    messageDiv.classList.remove("hidden");
    setTimeout(() => messageDiv.classList.add("hidden"), 5000);
  }

  async function updateTeacherStatus() {
    try {
      const response = await fetch("/auth/status");
      if (!response.ok) {
        throw new Error("Could not verify teacher sign-in status.");
      }

      const status = await response.json();
      isTeacher = status.authenticated;
      teacherControls.hidden = !isTeacher;
      teacherRequiredMessage.hidden = isTeacher;
      authButton.hidden = isTeacher;
      logoutButton.hidden = !isTeacher;
      if (isTeacher) {
        logoutButton.textContent = `Sign out (${status.username})`;
      }
      return true;
    } catch (error) {
      isTeacher = false;
      teacherControls.hidden = true;
      teacherRequiredMessage.hidden = false;
      authButton.hidden = false;
      logoutButton.hidden = true;
      console.error("Error checking teacher sign-in status:", error);
      showMessage("Could not verify sign-in status. Please refresh the page.", "error");
      return false;
    }
  }

  function renderActivity(name, details) {
    const spotsLeft = details.max_participants - details.participants.length;
    const participantsHtml =
      details.participants.length > 0
        ? `<div class="participants-section">
            <h5>Participants:</h5>
            <ul class="participants-list">
              ${details.participants
                .map((email) => {
                  const unregisterButton = isTeacher
                    ? `<button class="delete-btn"
                        data-activity="${escapeHtml(name)}"
                        data-email="${escapeHtml(email)}"
                        aria-label="Unregister ${escapeHtml(email)} from ${escapeHtml(name)}">❌</button>`
                    : "";
                  return `<li>
                    <span class="participant-email">${escapeHtml(email)}</span>
                    ${unregisterButton}
                  </li>`;
                })
                .join("")}
            </ul>
          </div>`
        : "<p><em>No participants yet</em></p>";

    const activityCard = document.createElement("div");
    activityCard.className = "activity-card";
    activityCard.innerHTML = `
      <h4>${escapeHtml(name)}</h4>
      <p>${escapeHtml(details.description)}</p>
      <p><strong>Schedule:</strong> ${escapeHtml(details.schedule)}</p>
      <p><strong>Availability:</strong> ${spotsLeft} spots left</p>
      <div class="participants-container">${participantsHtml}</div>
    `;
    activitiesList.appendChild(activityCard);

    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    activitySelect.appendChild(option);
  }

  async function fetchActivities() {
    try {
      const response = await fetch("/activities");
      if (!response.ok) {
        throw new Error("Failed to load activities.");
      }
      const activities = await response.json();

      activitiesList.innerHTML = "";
      activitySelect.replaceChildren(new Option("-- Select an activity --", ""));
      Object.entries(activities).forEach(([name, details]) => {
        renderActivity(name, details);
      });

      document.querySelectorAll(".delete-btn").forEach((button) => {
        button.addEventListener("click", handleUnregister);
      });
    } catch (error) {
      activitiesList.innerHTML =
        "<p>Failed to load activities. Please try again later.</p>";
      console.error("Error fetching activities:", error);
    }
  }

  async function handleUnregister(event) {
    const button = event.currentTarget;
    const activity = button.getAttribute("data-activity");
    const email = button.getAttribute("data-email");

    try {
      const response = await fetch(
        `/activities/${encodeURIComponent(
          activity
        )}/unregister?email=${encodeURIComponent(email)}`,
        { method: "DELETE" }
      );
      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Could not unregister the student.");
      }

      showMessage(result.message, "success");
      await fetchActivities();
    } catch (error) {
      showMessage(error.message || "Failed to unregister. Please try again.", "error");
      console.error("Error unregistering:", error);
    }
  }

  signupForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = document.getElementById("email").value;
    const activity = activitySelect.value;

    try {
      const response = await fetch(
        `/activities/${encodeURIComponent(
          activity
        )}/signup?email=${encodeURIComponent(email)}`,
        { method: "POST" }
      );
      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Could not sign up the student.");
      }

      showMessage(result.message, "success");
      signupForm.reset();
      await fetchActivities();
    } catch (error) {
      showMessage(error.message || "Failed to sign up. Please try again.", "error");
      console.error("Error signing up:", error);
    }
  });

  authButton.addEventListener("click", () => {
    loginError.classList.add("hidden");
    loginDialog.showModal();
  });

  document.getElementById("cancel-login").addEventListener("click", () => {
    loginDialog.close();
  });

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    loginError.classList.add("hidden");

    const username = document.getElementById("username").value;
    const password = document.getElementById("password").value;

    try {
      const response = await fetch("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Sign-in failed.");
      }

      if (!(await updateTeacherStatus())) {
        throw new Error("Could not verify teacher sign-in status.");
      }

      loginForm.reset();
      loginDialog.close();
      await fetchActivities();
      showMessage(`Signed in as ${result.username}.`, "success");
    } catch (error) {
      loginError.textContent = error.message || "Sign-in failed. Please try again.";
      loginError.className = "message error";
      console.error("Error signing in:", error);
    }
  });

  logoutButton.addEventListener("click", async () => {
    try {
      const response = await fetch("/auth/logout", { method: "POST" });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.detail || "Could not sign out.");
      }

      if (!(await updateTeacherStatus())) {
        throw new Error("Could not verify sign-out status.");
      }
      await fetchActivities();
      showMessage(result.message, "success");
    } catch (error) {
      showMessage(error.message || "Failed to sign out. Please try again.", "error");
      console.error("Error signing out:", error);
    }
  });

  async function initialize() {
    await updateTeacherStatus();
    await fetchActivities();
  }

  initialize();
});
