#!/usr/bin/env python3
"""
Example usage of the WebSocket Live App Server.

This script demonstrates how to send different React components
to the live app server.
"""

import asyncio
import json
import websockets

COMPONENTS = {
    "hello": """import React from 'react';

export function App() {
    return (
        <div style={{ 
            padding: '40px', 
            fontFamily: 'Arial, sans-serif',
            textAlign: 'center',
            backgroundColor: '#f0f8ff',
            minHeight: '100vh',
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center'
        }}>
            <h1 style={{ color: '#2c3e50', fontSize: '3em' }}>
                Hello from WebSocket! 👋
            </h1>
        </div>
    );
}""",
    "counter": """import React from 'react';

export function App() {
    const [count, setCount] = React.useState(0);
    
    return (
        <div style={{ 
            padding: '40px', 
            fontFamily: 'Arial, sans-serif',
            textAlign: 'center',
            backgroundColor: '#f8f9fa',
            minHeight: '100vh',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'center',
            alignItems: 'center'
        }}>
            <h1 style={{ color: '#343a40', marginBottom: '30px' }}>
                Interactive Counter
            </h1>
            <div style={{ 
                fontSize: '4em', 
                fontWeight: 'bold', 
                color: '#007bff',
                marginBottom: '30px'
            }}>
                {count}
            </div>
            <div>
                <button 
                    onClick={() => setCount(count - 1)}
                    style={{ 
                        padding: '15px 25px', 
                        fontSize: '18px', 
                        backgroundColor: '#dc3545', 
                        color: 'white', 
                        border: 'none', 
                        borderRadius: '8px',
                        cursor: 'pointer',
                        marginRight: '10px'
                    }}
                >
                    -
                </button>
                <button 
                    onClick={() => setCount(0)}
                    style={{ 
                        padding: '15px 25px', 
                        fontSize: '18px', 
                        backgroundColor: '#6c757d', 
                        color: 'white', 
                        border: 'none', 
                        borderRadius: '8px',
                        cursor: 'pointer',
                        marginRight: '10px'
                    }}
                >
                    Reset
                </button>
                <button 
                    onClick={() => setCount(count + 1)}
                    style={{ 
                        padding: '15px 25px', 
                        fontSize: '18px', 
                        backgroundColor: '#28a745', 
                        color: 'white', 
                        border: 'none', 
                        borderRadius: '8px',
                        cursor: 'pointer'
                    }}
                >
                    +
                </button>
            </div>
        </div>
    );
}""",
    "form": """import React from 'react';

export function App() {
    const [name, setName] = React.useState('');
    const [email, setEmail] = React.useState('');
    const [message, setMessage] = React.useState('');
    const [submitted, setSubmitted] = React.useState(false);
    
    const handleSubmit = (e) => {
        e.preventDefault();
        setSubmitted(true);
        setTimeout(() => setSubmitted(false), 3000);
    };
    
    return (
        <div style={{ 
            padding: '40px', 
            fontFamily: 'Arial, sans-serif',
            backgroundColor: '#e9ecef',
            minHeight: '100vh',
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center'
        }}>
            <div style={{
                backgroundColor: 'white',
                padding: '40px',
                borderRadius: '12px',
                boxShadow: '0 4px 6px rgba(0,0,0,0.1)',
                width: '100%',
                maxWidth: '500px'
            }}>
                <h1 style={{ 
                    color: '#495057', 
                    marginBottom: '30px',
                    textAlign: 'center'
                }}>
                    Contact Form
                </h1>
                
                {submitted && (
                    <div style={{
                        backgroundColor: '#d4edda',
                        color: '#155724',
                        padding: '15px',
                        borderRadius: '8px',
                        marginBottom: '20px',
                        textAlign: 'center'
                    }}>
                        Thanks {name}! Your message has been sent.
                    </div>
                )}
                
                <form onSubmit={handleSubmit}>
                    <div style={{ marginBottom: '20px' }}>
                        <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
                            Name:
                        </label>
                        <input
                            type="text"
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                            style={{
                                width: '100%',
                                padding: '12px',
                                border: '2px solid #ced4da',
                                borderRadius: '6px',
                                fontSize: '16px'
                            }}
                            required
                        />
                    </div>
                    
                    <div style={{ marginBottom: '20px' }}>
                        <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
                            Email:
                        </label>
                        <input
                            type="email"
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            style={{
                                width: '100%',
                                padding: '12px',
                                border: '2px solid #ced4da',
                                borderRadius: '6px',
                                fontSize: '16px'
                            }}
                            required
                        />
                    </div>
                    
                    <div style={{ marginBottom: '20px' }}>
                        <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
                            Message:
                        </label>
                        <textarea
                            value={message}
                            onChange={(e) => setMessage(e.target.value)}
                            rows={4}
                            style={{
                                width: '100%',
                                padding: '12px',
                                border: '2px solid #ced4da',
                                borderRadius: '6px',
                                fontSize: '16px',
                                resize: 'vertical'
                            }}
                            required
                        />
                    </div>
                    
                    <button 
                        type="submit"
                        style={{ 
                            width: '100%',
                            padding: '15px', 
                            fontSize: '18px', 
                            backgroundColor: '#007bff', 
                            color: 'white', 
                            border: 'none', 
                            borderRadius: '8px',
                            cursor: 'pointer',
                            fontWeight: 'bold'
                        }}
                    >
                        Send Message
                    </button>
                </form>
            </div>
        </div>
    );
}""",
}


async def send_component(component_name: str, component_code: str):
    """Send a React component to the WebSocket server."""
    uri = "ws://localhost:8765"

    try:
        async with websockets.connect(uri) as websocket:
            message = {"type": "runReactComponent", "appCode": component_code}

            await websocket.send(json.dumps(message))
            print(f"✅ Sent {component_name} component to server")

    except Exception as e:
        print(f"❌ Error sending {component_name}: {e}")


async def demo():
    """Run a demo showing different components."""
    print("🚀 Starting WebSocket Live App Demo")
    print("Make sure the WebSocket server is running on ws://localhost:8765")
    print("And the React app is running in your browser")
    print()

    for i, (name, code) in enumerate(COMPONENTS.items(), 1):
        print(f"📦 Sending component {i}/{len(COMPONENTS)}: {name}")
        await send_component(name, code)

        if i < len(COMPONENTS):
            print("⏳ Waiting 5 seconds before next component...")
            await asyncio.sleep(5)
            print()

    print("✨ Demo complete!")


async def interactive():
    """Interactive mode to send components."""
    print("🎮 Interactive Mode")
    print("Available components:")
    for name in COMPONENTS.keys():
        print(f"  - {name}")
    print("  - quit (to exit)")
    print()

    while True:
        try:
            choice = input("Enter component name: ").strip().lower()

            if choice == "quit":
                break
            elif choice in COMPONENTS:
                await send_component(choice, COMPONENTS[choice])
            else:
                print(f"❌ Unknown component: {choice}")

        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--demo":
        asyncio.run(demo())
    else:
        asyncio.run(interactive())
