// DOM Caching: store elements once to avoid searching the page tree repeatedly
const ActivityForm = document.getElementById('activity-form');
const titleInput = document.getElementById('activity-title');
const organiserInput = document.getElementById('activity-organiser');
const deleteBtn = document.getElementById('delete-btn');
const popupOverlay = document.getElementById('activity-popup-overlay');

const promoPopupOverlay = document.getElementById('promo-popup-overlay');
const promoForm = document.getElementById('promo-form');
const promoActivityInput = document.getElementById('promo-activity');
const promoTypeInput = document.getElementById('promo-type');
const promoPopupError = document.getElementById('promo-popup-error');
const promoSubmitButton = document.getElementById('promo-submit');
const promoDeleteButton = document.getElementById('promo-delete');

const calendarEl = document.getElementById("calendar");
const start = calendarEl.dataset.start;
const end = calendarEl.dataset.end;
const weeks = Number(calendarEl.dataset.weeks);

/** Opens the event popup and populates it with the provided details.
  * If an eventId is provided, it shows the delete button for editing mode. */
function openActivityPopup(start, end, eventId = null, title = '', organiserId = null) {
  popupOverlay.style.display = 'flex';
  ActivityForm.dataset.start = start;
  ActivityForm.dataset.end = end || '';
  ActivityForm.dataset.eventId = eventId || '';
  titleInput.value = title;
  organiserInput.value = organiserId || '';

  if (eventId) {
    deleteBtn.style.display = 'inline-block';
  } else {
    deleteBtn.style.display = 'none';
  }

  titleInput.focus();
}

/** Hides any popup overlay. */
function closePopups() {
    popupOverlay.style.display = 'none';
    promoPopupOverlay.style.display = 'none';
}

/** Sends a DELETE request to remove the currently opened event. */
function deleteActivity() {
  const eventId = ActivityForm.dataset.eventId;
  if (!eventId) return;

  fetch('/api/events/' + eventId, {
    method: 'DELETE'
  }).then(res => res.json()).then(data => {
    if (data.status === 'ok') {
      const event = window.calendar.getEventById(eventId);
      if (event) event.remove();
      closePopups();
    } else {
      alert("Error: " + (data.error || "Unknown server error"));
    }
  }).catch(err => {
    alert("Network error: " + err.message);
  });
}

// Event listeners for closing the popup via overlay click or Escape key
popupOverlay.addEventListener('click', closePopups);
promoPopupOverlay.addEventListener('click', closePopups);
document.addEventListener('keydown', (e) => {
  if (
      e.key === 'Escape' &&
      (popupOverlay.style.display === 'flex' ||
        promoPopupOverlay.style.display === 'flex')
  ) {
      closePopups();
  }
});

document.addEventListener("DOMContentLoaded", () => {
  // Helper to check current promo mode directly from localStorage
  function isPromoMode() {
    return localStorage.getItem('promoMode') === 'true';
  }

  let promoOptionsLoadError = "";

  /** Opens the promo form for a date. When an existing promo is supplied,
    * pre-fills its values and shows the delete button. */
  function openPromoPopup(date, promoEvent = null) {
      const isEditing = promoEvent !== null;

      promoForm.reset();
      promoForm.dataset.date = date;
      promoForm.dataset.promoId = isEditing
          ? promoEvent.extendedProps.promoId
          : "";

      if (isEditing) {
          promoActivityInput.value = promoEvent.extendedProps.activityId;
          promoTypeInput.value = promoEvent.extendedProps.typeId;
      }

      promoDeleteButton.style.display = isEditing ? "inline-block" : "none";
      promoSubmitButton.textContent = isEditing ? "Opslaan" : "Promo toevoegen";
      promoPopupError.textContent = promoOptionsLoadError;
      promoPopupOverlay.style.display = "flex";
      promoActivityInput.focus();
  }

  let selectedEventIds = [];

  /** Updates the visual selection of events based on the selectedEventIds array. */
  function updateSelection() {
    const allEventEls = document.querySelectorAll('[data-activity-id]');
    allEventEls.forEach(el => {
      const id = el.getAttribute('data-activity-id');
      if (selectedEventIds.includes(id)) {
        el.classList.add('selected-event');
      } else {
        el.classList.remove('selected-event');
      }
    });
  }

  /** Clears all selected events and updates the calendar visuals. */
  function clearSelection() {
    selectedEventIds = [];
    updateSelection();
  }

  /** Toggles an event's selection state (shift-click behavior). */
  function toggleSelect(eventId) {
    if (selectedEventIds.includes(eventId)) {
      selectedEventIds = selectedEventIds.filter(id => id !== eventId);
    } else {
      selectedEventIds.push(eventId);
    }
    updateSelection();
  }

  /** Selects a single event, clearing any previous selections. */
  function selectSingle(eventId) {
    selectedEventIds = [eventId];
    updateSelection();
  }

  /** Sends a PUT request to update an event's start and end dates. */
  function saveActivityDates(eventId, startdate, enddate) {
    fetch('/api/events/' + eventId, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        startdate: startdate,
        enddate: enddate
      })
    }).then(res => {
      if (!res.ok) alert("Failed to save event change");
    });
  }

  /** Saves a dragged promo's new date; revert the drag if saving fails. */
  async function savePromoDate(event, revert) {
      const promoId = event.extendedProps.promoId;

      try {
          const response = await fetch(`/api/promos/${promoId}`, {
              method: "PUT",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                  date: event.startStr,
                  activity: event.extendedProps.activityId,
                  type: event.extendedProps.typeId
              })
          });

          const data = await response.json().catch(() => ({}));
          if (!response.ok) {
              throw new Error(data.error || "Could not move promo.");
          }
      } catch (error) {
          revert();
          alert(error.message);
      }
  }

  /** Triggered when clicking an empty date cell on the calendar. */
  function onDateClick(info) {
    clearSelection();
    if (isPromoMode()) {
        openPromoPopup(info.dateStr);
    } else {
        openActivityPopup(info.dateStr, null, null, '');
    }
  }

  /** Triggered when selecting a range of dates on the calendar. */
  function onSelect(info) {
    // In promo mode, cancel multi-day selections (disables drag-to-create)
    if (!isPromoMode()) {
      openActivityPopup(info.startStr, info.endStr, null, '');
    }
  }

  /** Triggered when clicking on an existing event. */
  function onEventClick(info) {
      const eventId = info.event.id;

      if (info.jsEvent.shiftKey) {
          toggleSelect(eventId);
          return;
      }

      const wasSelected = selectedEventIds.includes(eventId);
      selectSingle(eventId);

      if (wasSelected) {
          if (info.event.extendedProps.eventType === "promo") {
              openPromoPopup(info.event.startStr, info.event);
          } else {
              openActivityPopup(
                  info.event.startStr,
                  info.event.endStr,
                  info.event.id,
                  info.event.title,
                  info.event.extendedProps.organiser
              );
          }
      }
  }

  /** Triggered when an event element is rendered to the DOM. */
  function onEventDidMount(info) {
    info.el.setAttribute('data-activity-id', info.event.id);
  }

  /** Triggered when an event is dragged and dropped to a new date. */
  function onEventDrop(info) {
      if (info.event.extendedProps.eventType === "promo") {
          savePromoDate(info.event, () => info.revert());
      } else {
          saveActivityDates(info.event.id, info.event.startStr, info.event.endStr);
      }

      // Reapply selection styling after FullCalendar rerenders.
      requestAnimationFrame(() => updateSelection());
  }

  /** Triggered when an event is dropped or the drag is cancelled. */
  function onEventDragStop(info) {
    // Re-apply selection styling in case the drag overwrote the DOM classes
    requestAnimationFrame(() => updateSelection());
  }

  /** Triggered when an event is resized to a new duration. */
  function onEventResize(info) {
      if (info.event.extendedProps.eventType === "promo") {
          info.revert();
          return;
      }

      saveActivity(info.event.id, info.event.startStr, info.event.endStr);
  }

  /** Store calendar scroll progress for next load */
  let calendarScrollInitialized = false;

  function rememberCalendarScroll() {
      const calendarDiv = document.getElementById("calendar");

      // Find the first element with a vertical scrollbar.
      const scroller = [calendarDiv, ...calendarDiv.querySelectorAll("*")]
          .find(element => {
              const overflow = getComputedStyle(element).overflowY;
              return ["auto", "scroll"].includes(overflow)
                  && element.scrollHeight > element.clientHeight;
          });

      if (!scroller) {
          console.log("Calendar scrollbar not found");
          calendarDiv.style.visibility = "visible"; // Show it even if no scroller exists
          return;
      }

      calendarScrollInitialized = true; // Add this

      // Restore the previous position.
      const savedPosition = localStorage.getItem("calendarScrollTop");
      if (savedPosition !== null) {
          scroller.scrollTop = Number(savedPosition);
      }

      // Show it after the position has been restored.
      calendarDiv.style.visibility = "visible";

      // Save the position whenever it changes.
      scroller.addEventListener("scroll", () => {
          localStorage.setItem("calendarScrollTop", scroller.scrollTop);
      });
  }

  // Initialize and render the FullCalendar instance with custom settings
  window.calendar = new FullCalendar.Calendar(
    document.getElementById("calendar"),
    {
      initialView: "promoGrid", // custom view with exact date range
      validRange: { start: start, end: end }, // restricts active days
      initialDate: start, //
      views: {
        promoGrid: {
          type: "dayGrid",
          duration: { weeks: weeks }, // renders a 5-month continuous grid
        }
      },
      locale: "nl",   // set languege for day/month labels
      firstDay: 1,    // starts each week on Monday (0 = Sunday)
      dayHeaderFormat: { weekday: "short" }, // days are 2 characters
      monthStartFormat: { month: 'long' }, // months show no number
      dayCellTopInnerClass: (info) =>
        info.text !== info.dayNumberText ? "year-month-label" : "",
      dayHeaderInnerClass: "year-day-header", // set class of month label for custom styling
      events: document.getElementById("calendar").dataset.eventsUrl, // take events from API

      // Loads previous scrollbar progress
      loading(isLoading) {
          if (!isLoading) {
              // Give the calendar time to update its layout.
              requestAnimationFrame(() => {
                  requestAnimationFrame(rememberCalendarScroll);
              });
          }
      },

      // Interaction options
      selectable: true,    // enable selecting multiple days
      selectMirror: true,  // show a ghost element while selecting
      editable: true,      // allow dragging and resizing events
      dayMaxEvents: true,  // allow "more" link when multiple events

      // Callbacks
      dateClick: onDateClick,
      select: onSelect,
      eventClick: onEventClick,
      eventDidMount: onEventDidMount,
      eventDrop: onEventDrop,
      eventDragStop: onEventDragStop,
      eventResize: onEventResize
    }
  );

  calendar.render();

  // Enable date-range selection only in activity mode.
  let promoSource = null;

  function updateCalendarMode(promoModeEnabled) {
      clearSelection();

      calendar.setOption("selectable", !promoModeEnabled);

      if (promoModeEnabled) {
          calendar.unselect();

          // Load promos alongside the existing activities.
          if (!promoSource) {
              promoSource = calendar.addEventSource({
                  id: "promo-events",
                  url: "/api/promos"
              });
          }
      } else if (promoSource) {
          // Remove promos from the calendar, not from the database.
          promoSource.remove();
          promoSource = null;
      }
  }

  // Apply the saved mode when the page loads.
  updateCalendarMode(isPromoMode());

  // Update immediately when the toggle changes in this tab.
  const promoToggle = document.getElementById("promo-mode-toggle");

  if (promoToggle) {
      promoToggle.addEventListener("change", (event) => {
          updateCalendarMode(event.target.checked);
      });
  }

  // Also update if the mode changes in another tab.
  window.addEventListener("storage", (event) => {
      if (event.key === "promoMode") {
          updateCalendarMode(event.newValue === "true");
      }
  });

  // Fetch organiser and populate the dropdown with options from the database
  fetch('/api/organiser').then(res => res.json()).then(organiser => {
    organiser.forEach(org => {
      const option = document.createElement('option');
      option.value = org.id;
      option.textContent = org.name;
      organiserInput.appendChild(option);
    });
  });

  // Load the activities and promo types available to this user.
  fetch("/api/promo-options")
      .then(async response => {
          if (!response.ok) throw new Error("Could not load promo options");
          return response.json();
      })
      .then(({ activities, types }) => {
          activities.forEach(activity => {
              const option = document.createElement("option");
              option.value = activity.id;
              option.textContent = activity.title;
              promoActivityInput.appendChild(option);
          });

          types.forEach(type => {
              const option = document.createElement("option");
              option.value = type.id;
              option.textContent = `${type.title} (${type.shortcode})`;
              promoTypeInput.appendChild(option);
          });
      })
      .catch(error => {
          console.error(error);
          promoOptionsLoadError = "Kon activiteiten en promotypes niet laden. Herlaad de pagina.";
          promoPopupError.textContent = promoOptionsLoadError;
      });

  // ask for confirmation before exporting to google calendar
  const google_export_form = document.getElementById("google-calendar-export");

  google_export_form?.addEventListener("submit", () => {
    if (!window.confirm("Wil je alle activiteiten in de actieve kalendar exporteren?")) {
      event.preventDefault();
      return;
    }
  });


  // make ID's of selected events available when submitting generate-promos-form
  const form = document.getElementById("generate-promos-form");

  form?.addEventListener("submit", () => {
    // check that any event was selected
    if (selectedEventIds.length === 0) {
            event.preventDefault();
            alert("Er moet ten minste 1 activiteit geselecteerd zijn.");
            return;
    }

    // check that no promos were selected
        if (selectedEventIds.some(id => !/^\d+$/.test(String(id)))) {
            event.preventDefault();
            alert("Er mogen geen promomomenten geselecteerd zijn.");
            return;
    }

    // ask user for confirmation
    if (!window.confirm("Wil je promomomenten genereren voor elke geselecteerde activiteit?")) {
            event.preventDefault();
            return;
    }

    form.querySelectorAll('input[name="event_ids"]').forEach(input => input.remove()); // fetch selected events

    selectedEventIds.forEach(id => {
        const input = document.createElement("input");
        input.type = "hidden";
        input.name = "event_ids";
        input.value = id;
        form.appendChild(input);
    });
  });

  // Create a promo or update the selected promo, then refresh the calendar.
  promoForm.addEventListener("submit", async event => {
      event.preventDefault();
      promoSubmitButton.disabled = true;
      promoPopupError.textContent = "";

      const promoId = promoForm.dataset.promoId;
      const isEditing = promoId !== "";

      try {
          const response = await fetch(
              isEditing ? `/api/promos/${promoId}` : "/api/promos",
              {
                  method: isEditing ? "PUT" : "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({
                      date: promoForm.dataset.date,
                      activity: promoActivityInput.value,
                      type: promoTypeInput.value
                  })
              }
          );

          const data = await response.json().catch(() => ({}));
          if (!response.ok) {
              throw new Error(data.error || "Promo kon niet worden opgeslagen.");
          }

          closePopups();
          window.calendar.refetchEvents();
      } catch (error) {
          promoPopupError.textContent = error.message;
      } finally {
          promoSubmitButton.disabled = false;
      }
  });

  // Delete the promo currently open in the popup.
  promoDeleteButton.addEventListener("click", async () => {
      const promoId = promoForm.dataset.promoId;
      if (!promoId) return;

      promoDeleteButton.disabled = true;
      promoPopupError.textContent = "";

      try {
          const response = await fetch(`/api/promos/${promoId}`, {
              method: "DELETE"
          });

          const data = await response.json().catch(() => ({}));
          if (!response.ok) {
              throw new Error(data.error || "Promo kon niet worden verwijderd.");
          }

          clearSelection();
          closePopups();
          window.calendar.refetchEvents();
      } catch (error) {
          promoPopupError.textContent = error.message;
      } finally {
          promoDeleteButton.disabled = false;
      }
  });

  // Handle ActivityForm submission: create or update event via API and update the calendar
  ActivityForm.addEventListener('submit', (e) => {
    e.preventDefault();
    const title = titleInput.value;
    const organiser = organiserInput.value;
    if (!title || !organiser) return;

    const start = ActivityForm.dataset.start;
    const end = ActivityForm.dataset.end;

    const eventId = ActivityForm.dataset.eventId;
    const isEditing = eventId !== '' && eventId !== null && eventId !== 'null';
    const url = isEditing ? `/api/events/${eventId}` : '/api/events';
    const method = isEditing ? 'PUT' : 'POST';

    fetch(url, {
      method: method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: title,
        organiser: organiser,
        startdate: start,
        enddate: end
      })
    }).then(async res => {
      // Try to parse JSON (works for both 200 and 500 errors)
      try {
        const data = await res.json();
        if (res.ok) {
          if (isEditing) {
            // Update existing event
            const event = window.calendar.getEventById(eventId);
            if (event) event.setProp('title', title);
          } else {
            // Add new event
            window.calendar.addEvent(data);
          }
          closePopups();
        } else {
          // Show the specific error from the backend
          alert("Error: " + (data.error || "Unknown server error"));
        }
      } catch (e) {
        alert("Server returned an unexpected response. Check your Flask terminal.");
      }
    }).catch(err => {
      alert("Network error: " + err.message);
    });
  });
});
