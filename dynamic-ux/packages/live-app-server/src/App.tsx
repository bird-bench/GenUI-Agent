import { Stack } from "@mui/material";
import { RemoteAppHost } from "./selfRepair/RemoteAppHost";

export function App() {
    return (
        <Stack width="100vw" height="100vh" alignItems="center" justifyContent="center" position="relative" overflow="auto">
            <Stack width="fit-content" height="fit-content" overflow="auto">
                <RemoteAppHost />
            </Stack>
        </Stack>
    );
}
