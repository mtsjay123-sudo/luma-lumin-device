// The card beside System Settings may ask the app for exactly two things.
"use strict";
const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("lumaAccess", {
  drag: () => ipcRenderer.send("luma:access-drag"),
  close: () => ipcRenderer.send("luma:access-close"),
});
