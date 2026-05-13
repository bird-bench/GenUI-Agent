import "./main.css";
import "./theme.css";
import React from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { CssBaseline } from "@mui/material";

const root = document.getElementById("root");
if (!root) {
    throw new Error("Root element not found");
}

createRoot(root).render(
    <React.StrictMode>
        <CssBaseline />
        <App />
    </React.StrictMode>,
);
