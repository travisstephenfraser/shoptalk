import { mount } from "svelte";
import "./design/tokens.css";
import "./design/components.css";
import App from "./App.svelte";

mount(App, { target: document.getElementById("app")! });
