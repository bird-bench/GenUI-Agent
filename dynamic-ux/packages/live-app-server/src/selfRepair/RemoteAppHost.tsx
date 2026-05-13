import React from "react";
import {
    formatError,
    TypescriptRuntime,
    RuntimeError,
    TranspileError,
    TypescriptGuest,
} from "@msr-cambridge-uk/dynamic-guest";
import { packageProvider } from "../packages";

const apiCode = `
export async function submitData(data: object): Promise<void> {
   // write to local storage
   localStorage.setItem('userState', JSON.stringify(data));
}`

export function RemoteAppHost() {
    const [wsAppCode, setWsAppCode] = React.useState<string | null>(null);
    const [connectionStatus, setConnectionStatus] = React.useState<'connecting' | 'connected' | 'disconnected' | 'error'>('connecting');
    const wsRef = React.useRef<WebSocket | null>(null);
    const reconnectTimeoutRef = React.useRef<NodeJS.Timeout | null>(null);
    
    // Extract GUID from URL parameters
    const clientGuid = React.useMemo(() => {
        const urlParams = new URLSearchParams(window.location.search);
        const guid = urlParams.get('guid');
        if (!guid) {
            console.warn('No GUID found in URL parameters. Using default GUID.');
            return 'default-client';
        }
        return guid;
    }, []);

    const connectWebSocket = React.useCallback(() => {
        // Prevent multiple simultaneous connections
        if (wsRef.current?.readyState === WebSocket.CONNECTING) {
            console.log('WebSocket connection already in progress');
            return;
        }
        
        // Close existing connection if any
        if (wsRef.current && wsRef.current.readyState !== WebSocket.CLOSED) {
            wsRef.current.close();
        }
        
        console.log(`Attempting WebSocket connection to ws://localhost:8765/client/${clientGuid}`);
        setConnectionStatus('connecting');
        
        try {
            const ws = new WebSocket(`ws://localhost:8765/client/${clientGuid}`);
            wsRef.current = ws;
            
            // Set a connection timeout
            const connectionTimeout = setTimeout(() => {
                if (ws.readyState === WebSocket.CONNECTING) {
                    console.log('WebSocket connection timeout');
                    ws.close();
                    setConnectionStatus('error');
                }
            }, 5000); // 5 second timeout
            
            ws.onopen = () => {
                clearTimeout(connectionTimeout);
                console.log('WebSocket connected successfully');
                setConnectionStatus('connected');
                // Clear any pending reconnection attempts
                if (reconnectTimeoutRef.current) {
                    clearTimeout(reconnectTimeoutRef.current);
                    reconnectTimeoutRef.current = null;
                }
            };
            
            ws.onmessage = (event) => {
                try {
                    const message = JSON.parse(event.data);
                    if (message.type === 'runReactComponent' && message.appCode) {
                        console.log('Received runReactComponent message with appCode');
                        setWsAppCode(message.appCode);
                    }
                } catch (error) {
                    console.error('Error parsing WebSocket message:', error);
                }
            };
            
            ws.onerror = (error) => {
                clearTimeout(connectionTimeout);
                console.error('WebSocket error:', error);
                setConnectionStatus('error');
            };
            
            ws.onclose = (event) => {
                clearTimeout(connectionTimeout);
                console.log('WebSocket disconnected:', event.code, event.reason);
                setConnectionStatus('disconnected');
                
                // Only attempt reconnection for unexpected closures and if not already scheduled
                if (event.code !== 1000 && !reconnectTimeoutRef.current) { // 1000 is normal closure
                    console.log('Scheduling reconnection in 3 seconds...');
                    reconnectTimeoutRef.current = setTimeout(() => {
                        reconnectTimeoutRef.current = null;
                        console.log('Attempting to reconnect...');
                        connectWebSocket();
                    }, 3000);
                }
            };
        } catch (error) {
            console.error('Failed to create WebSocket connection:', error);
            setConnectionStatus('error');
        }
    }, []);

    // WebSocket connection for receiving app code updates
    React.useEffect(() => {
        // Add a small delay to avoid race conditions on component mount
        const initialConnectionTimer = setTimeout(() => {
            connectWebSocket();
        }, 100);
        
        return () => {
            clearTimeout(initialConnectionTimer);
            
            if (reconnectTimeoutRef.current) {
                clearTimeout(reconnectTimeoutRef.current);
                reconnectTimeoutRef.current = null;
            }
            
            if (wsRef.current) {
                wsRef.current.close(1000); // Normal closure
            }
        };
    }, [connectWebSocket]);

    const getElement = React.useCallback((error: Error | null, runtime: TypescriptRuntime | null) => {
        if (error) {
            return <pre>{formatError(error)}</pre>;
        }
        if (!runtime) {
            return undefined;
        }
        const { Component } = runtime.require("./Component");
        const comp = <div id="component-container" style={{padding: "5px"}}><Component /></div>;
        console.log("loaded");
        return comp;
    }, []);

    const onError = React.useCallback(
        (error: Error | null) => {
            if (error instanceof RuntimeError || error instanceof TranspileError) {
                console.error("Asking LLM to fix error:", error);
                //setQueryInput({ prompt: `Fix this error:\n\n${formatError(error)}`, lastAppCode: appCode });
            } else if (error) {
                console.error("Unhandled error:", error);
            }
        },
        [],
    );

    if (!wsAppCode) {
        // Show connection status while waiting for app code
        const statusMessages = {
            connecting: 'Connecting to WebSocket server...',
            connected: 'Connected. Waiting for app code...',
            disconnected: 'Disconnected from server. Attempting to reconnect...',
            error: 'Connection error. Check if the WebSocket server is running on ws://localhost:8765'
        };
        
        return (
            <div style={{ padding: '20px', fontFamily: 'monospace' }}>
                <div style={{ marginBottom: '10px', fontSize: '14px', color: '#666' }}>
                    Client GUID: <code>{clientGuid}</code>
                </div>
                <div style={{ 
                    color: connectionStatus === 'connected' ? 'green' : 
                           connectionStatus === 'error' ? 'red' : 'orange' 
                }}>
                    Status: {connectionStatus}
                </div>
                <div style={{ marginTop: '10px' }}>
                    {statusMessages[connectionStatus]}
                </div>
                {connectionStatus === 'error' && (
                    <div style={{ marginTop: '10px', fontSize: '12px', color: '#666' }}>
                        Make sure the WebSocket server is running:
                        <br />
                        <code>python websocket_server.py</code>
                    </div>
                )}
            </div>
        );
    }

    const nocheck = true;
    const extendedCode = nocheck ? "//@ts-nocheck\n"+wsAppCode : wsAppCode;
    
    return (
        <>
            <TypescriptGuest
                project={{
                    files: [
                        ["Component.tsx", extendedCode],
                        ["api.ts", apiCode],
                    ],
                    rootFilePaths: ["Component.tsx"],
                    optionOverrides: { noCheck: false },
                }}
                packageProvider={packageProvider}
                getElement={getElement}
                onError={onError}
            />
        </>
    );
}
