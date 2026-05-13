#!/usr/bin/env python3
"""
runner.py
---------
Run multiple 'code blocks' in parallel using a *single* Playwright browser
instance and a new context for each block.

Dependencies
------------
    pip install playwright==1.* websockets==12.* aiofiles
    playwright install chromium
"""

import asyncio
import json
import uuid
from pathlib import Path
from typing import Iterable

import aiofiles
import websockets  # type: ignore
from playwright.async_api import async_playwright, Page

sample_component1 = """import React from 'react';
import { submitData } from './api';
import { 
    Box, 
    Button, 
    TextField, 
    Typography, 
    Stack 
} from '@mui/material';

export function Component() {
    const [message, setMessage] = React.useState('Hello from WebSocket1');
    const [color, setColor] = React.useState('#3498db');
    
    const colors = ['#e74c3c', '#2ecc71', '#f39c12', '#9b59b6'];
    
    const changeColor = () => {
        const randomColor = colors[Math.floor(Math.random() * colors.length)];
        setColor(randomColor);
        submitData({ message, randomColor });
    };
    
    return (
        <Box
            sx={{
                p: 3,
                textAlign: 'center',
                maxWidth: '400px',
                bgcolor: 'background.paper',
                borderRadius: 2,
                boxShadow: 2
            }}
        >
            <Stack spacing={3} alignItems="center">
                <Typography 
                    variant="h4" 
                    component="h1"
                    sx={{ 
                        color: color,
                        fontWeight: 'bold'
                    }}
                >
                    {message}
                </Typography>
                
                <Typography 
                    variant="body1" 
                    component="p"
                    color="text.secondary"
                >
                    This React component was delivered via WebSocket!
                </Typography>
                
                <Button
                    variant="contained"
                    size="large"
                    onClick={changeColor}
                    sx={{
                        backgroundColor: color,
                        '&:hover': {
                            backgroundColor: color,
                            opacity: 0.8
                        },
                        px: 3,
                        py: 1.5,
                        borderRadius: 2
                    }}
                >
                    Change Color
                </Button>
                
                <TextField
                    fullWidth
                    variant="outlined"
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder="Enter a message"
                    sx={{ 
                        '& .MuiOutlinedInput-root': {
                            borderRadius: 2
                        }
                    }}
                />
            </Stack>
        </Box>
    );
}"""

sample_component2 = """import React from 'react';
import { submitData } from './api';
import { 
    Button, 
    Input, 
    Card, 
    CardContent, 
    CardDescription, 
    CardFooter, 
    CardHeader, 
    CardTitle 
} from '@msr-cambridge-uk/spark-ux';

export function Component() {
    const [message, setMessage] = React.useState('Hello from WebSocket2');
    const [color, setColor] = React.useState('#3498db');
    
    const colors = ['#e74c3c', '#2ecc71', '#f39c12', '#9b59b6'];
    
    const changeColor = () => {
        const randomColor = colors[Math.floor(Math.random() * colors.length)];
        setColor(randomColor);
        submitData({ message, randomColor });
    };
    
    return (
        <Card className="w-full max-w-md">
            <CardHeader className="text-center">
                <CardTitle 
                    className="text-2xl font-bold mb-2"
                    style={{ color: color }}
                >
                    {message}
                </CardTitle>
                <CardDescription className="text-base">
                    This React component was delivered via WebSocket!
                </CardDescription>
            </CardHeader>
            
            <CardContent className="space-y-4">
                <Button 
                    onClick={changeColor}
                    className="w-full"
                    style={{ 
                        backgroundColor: color,
                        borderColor: color
                    }}
                    size="lg"
                >
                    Change Color
                </Button>
                
                <Input
                    type="text"
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder="Enter a message"
                    className="w-full"
                />
            </CardContent>
            
            <CardFooter className="text-center">
                <p className="text-sm text-muted-foreground w-full">
                    Built with spark-ux components
                </p>
            </CardFooter>
        </Card>
    );
}"""

sample_component3 = """
import React, { useState } from "react";
import { submitData } from "./api";

// BASIC PRODUCT & USER INFO BASED ON HISTORY
const PRODUCT_NAME = "Giant Talon 2 Mountain Bike";
const PRODUCT_ID = "PRD10023";
const USER_ID = "USR91003";
const PREFERRED_BRANDS = ["Giant", "Shimano"];
const CYCLING_DISCIPLINES = ["Mountain", "Commute"];
const FEEDBACK = {
  comments: "Bike quality exceeded expectations.",
  rating: 4.9,
  date: "2024-05-28",
};
const SUGGESTED_ACCESSORY = "Shimano XT Helmet";
const SERVICE_BOOKING = {
  type: "Tune-up",
  date: "2024-06-07",
};

type ColorOption = {
  key: string;
  label: string;
  hex: string;
};

const COLOR_OPTIONS: ColorOption[] = [
  { key: "red", label: "Red", hex: "#ef4444" },
  { key: "blue", label: "Blue", hex: "#3b82f6" },
  { key: "black", label: "Black", hex: "#1e293b" },
  { key: "custom", label: "Custom Color", hex: "" },
];

type AccessoryOption = {
  label: string;
  value: string;
};
const ACCESSORY_OPTIONS: AccessoryOption[] = [
  { label: "Shimano XT Helmet", value: "Shimano XT Helmet" },
  { label: "ENVE Carbon Handlebar", value: "ENVE Carbon Handlebar" },
  { label: "Lezyne Macro Drive 1100XL Light", value: "Lezyne Macro Drive 1100XL Light" },
  { label: "Fizik Antares R1 Saddle", value: "Fizik Antares R1 Saddle" },
  { label: "No additional accessories", value: "" },
];

interface CustomizationData {
  desiredColor: string; // key / value of ColorOption
  customColorName?: string;
  accessories: string[]; // values (may be empty array)
  details: string;
  contactPhone: string;
}

type FormState = "idle" | "submitting" | "success" | "error";

export function Component(): JSX.Element {
  const [form, setForm] = useState<CustomizationData>({
    desiredColor: "red",
    accessories: [SUGGESTED_ACCESSORY],
    details: "",
    contactPhone: "",
  });
  const [formState, setFormState] = useState<FormState>("idle");
  const [errorMsg, setErrorMsg] = useState<string>("");

  // Validation
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const isCustomColor = form.desiredColor === "custom";

  function handleInputChange<T extends keyof CustomizationData>(
    key: T,
    value: CustomizationData[T]
  ) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  // Simple validation rules
  function validate(): Record<string, string> {
    const errors: Record<string, string> = {};
    if (!form.contactPhone.trim()) {
      errors.contactPhone = "Phone number is required.";
    } else if (!/^(\+?\d[\d-. ]{7,})$/.test(form.contactPhone.trim())) {
      errors.contactPhone = "Please enter a valid phone number.";
    }
    if (isCustomColor && !(form.customColorName && form.customColorName.trim().length > 1)) {
      errors.customColorName = "Please specify your custom color.";
    }
    if (form.accessories.length === 0) {
      errors.accessories = "Please select at least one accessory or choose 'No additional accessories'.";
    }
    return errors;
  }

  const errors = validate();
  const isValid = Object.keys(errors).length === 0;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setTouched({ contactPhone: true, accessories: true, customColorName: true });
    if (!isValid) {
      setFormState("error");
      setErrorMsg("Please correct the errors above and try again.");
      return;
    }
    setFormState("submitting");
    setErrorMsg("");
    // Compose the payload
    const payload = {
      user_id: USER_ID,
      product_id: PRODUCT_ID,
      product_name: PRODUCT_NAME,
      preferred_brands: PREFERRED_BRANDS,
      cycling_disciplines: CYCLING_DISCIPLINES,
      feedback_history: [
        {
          comments: FEEDBACK.comments,
          rating: FEEDBACK.rating,
          date: FEEDBACK.date,
        },
      ],
      service_booking_info: SERVICE_BOOKING,
      customization_requirements: {
        additional_accessories: form.accessories.filter(Boolean),
        desired_color:
          form.desiredColor === "custom"
            ? form.customColorName?.trim()
            : COLOR_OPTIONS.find((c) => c.key === form.desiredColor)?.label,
        context: form.details?.trim() || "",
      },
      contact_phone: form.contactPhone.trim(),
    };
    try {
      await submitData(payload);
      setFormState("success");
    } catch (e) {
      setFormState("error");
      setErrorMsg("There was an error submitting your request. Please try again.");
    }
  }

  function handleAccessoryToggle(value: string) {
    setForm((f) => {
      let newAccessories;
      // If user chooses "No additional accessories" (value == "")
      if (value === "") {
        newAccessories = [""];
      } else {
        newAccessories = f.accessories.filter((v) => v !== "");
        if (f.accessories.includes(value)) {
          newAccessories = newAccessories.filter((v) => v !== value);
        } else {
          newAccessories.push(value);
        }
        // Remove "No additional accessories" if any other are selected
      }
      return { ...f, accessories: newAccessories };
    });
    setTouched((t) => ({ ...t, accessories: true }));
  }

  // Visual feedback
  function renderSuccess() {
    return (
      <div className="max-w-2xl mx-auto mt-8">
        <div className="border border-emerald-500 bg-white p-6 rounded-xl shadow-sm flex flex-col items-center">
          <svg className="w-12 h-12 text-emerald-500 mb-4" viewBox="0 0 24 24" fill="none">
            <circle cx="12" cy="12" r="12" fill="#10b981" opacity="0.13" />
            <path
              d="M7 12.5l3 3 7-7"
              stroke="#10b981"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <h2 className="text-xl font-medium text-slate-800 mb-2 text-center">
            Request Submitted!
          </h2>
          <p className="text-base text-slate-700 text-center mb-2">
            Your customization quote for the <span className="font-semibold">{PRODUCT_NAME}</span> has been received.
          </p>
          <p className="text-sm text-slate-500 text-center">
            Our experts will review your preferences and get back to you with a personalized quote soon.
          </p>
        </div>
      </div>
    );
  }

  function renderForm() {
    return (
      <form
        onSubmit={handleSubmit}
        className="flex flex-col space-y-6"
        autoComplete="off"
        aria-label="Product customization quote request"
      >
        {/* Product Summary Card */}
        <section
          className="border border-slate-300 rounded-xl shadow-sm bg-white hover:shadow-md transition-shadow duration-200 ease-in-out p-6 flex flex-col sm:flex-row gap-4"
          aria-label="Product Information"
        >
          <div className="flex-1">
            <h1 className="text-2xl font-semibold text-slate-900 font-sans mb-1">{PRODUCT_NAME}</h1>
            <div className="text-base text-slate-700 font-sans mb-2">
              Category: <span className="font-medium capitalize">Mountain Bike</span>
            </div>
            <div className="mb-2">
              <span className="inline-flex items-center px-2 py-1 bg-slate-50 rounded text-xs text-slate-800 mr-2">
                Preferred: {PREFERRED_BRANDS.join(", ")}
              </span>
              <span className="inline-flex items-center px-2 py-1 bg-slate-50 rounded text-xs text-slate-800">
                Ride: {CYCLING_DISCIPLINES.join(", ")}
              </span>
            </div>
            <div className="flex items-center space-x-2 mt-2">
              <svg className="w-5 h-5 text-emerald-500" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
                <path d="M6 12.5l3 3 7-7" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span className="text-xs text-emerald-600 font-medium">
                Last Feedback: "{FEEDBACK.comments}" ({FEEDBACK.rating}/5)
              </span>
            </div>
          </div>
          <div className="flex flex-col items-end justify-between">
            <span className="inline-flex items-center px-2 py-1 bg-indigo-50 rounded text-xs text-indigo-700 font-medium mb-4 sm:mb-0">
              <svg className="h-4 w-4 mr-1" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
                <circle cx="12" cy="12" r="10" />
                <path d="M12 6v6l4 2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              Last serviced: {SERVICE_BOOKING.type} ({SERVICE_BOOKING.date})
            </span>
          </div>
        </section>

        {/* Customization Form Card */}
        <section
          className="border border-slate-300 rounded-xl shadow-sm bg-white hover:shadow-md transition-shadow duration-200 ease-in-out p-6"
          aria-label="Customization Choices"
        >
          <h2 className="text-xl font-medium text-slate-800 font-sans mb-6">Request Your Customization</h2>
          {/* Color Selection */}
          <div className="mb-4">
            <label htmlFor="color" className="block mb-2 text-base text-slate-700 font-sans font-medium">
              Desired Color
            </label>
            <div className="flex flex-wrap gap-4">
              {COLOR_OPTIONS.map((color) => (
                <button
                  type="button"
                  aria-label={`Select color ${color.label}`}
                  key={color.key}
                  className={`flex items-center space-x-2 px-3 py-2 rounded-lg border transition-colors duration-150 ${
                    form.desiredColor === color.key
                      ? "border-indigo-600 ring-2 ring-indigo-500/30 bg-indigo-50"
                      : "border-slate-300 hover:bg-slate-50"
                  }`}
                  onClick={() => handleInputChange("desiredColor", color.key)}
                >
                  {color.hex && (
                    <span
                      className="inline-block w-5 h-5 rounded-full border border-slate-300"
                      style={{ background: color.hex }}
                      aria-hidden="true"
                    ></span>
                  )}
                  <span
                    className={`text-sm font-medium ${
                      form.desiredColor === color.key
                        ? "text-indigo-700"
                        : "text-slate-700"
                    }`}
                  >
                    {color.label}
                  </span>
                </button>
              ))}
            </div>
            {isCustomColor && (
              <div className="mt-4">
                <label
                  htmlFor="customColorName"
                  className="block mb-1 text-sm text-slate-700"
                >
                  Specify Custom Color
                </label>
                <input
                  id="customColorName"
                  name="customColorName"
                  type="text"
                  className={`w-full border border-slate-300 rounded-md px-3 py-2 bg-white text-slate-900 focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all duration-150 ${
                    touched.customColorName && errors.customColorName
                      ? "border-red-600"
                      : ""
                  }`}
                  value={form.customColorName || ""}
                  onBlur={() => setTouched((t) => ({ ...t, customColorName: true }))}
                  onChange={(e) => handleInputChange("customColorName", e.target.value)}
                  disabled={formState === "submitting"}
                  aria-invalid={!!(touched.customColorName && errors.customColorName)}
                  aria-describedby={
                    touched.customColorName && errors.customColorName ? "customColorName-error" : undefined
                  }
                />
                {touched.customColorName && errors.customColorName && (
                  <span
                    className="text-sm text-red-600 mt-1 block"
                    id="customColorName-error"
                  >
                    {errors.customColorName}
                  </span>
                )}
              </div>
            )}
          </div>

          {/* Accessory Selection */}
          <div className="mb-4">
            <label className="block mb-2 text-base text-slate-700 font-sans font-medium mb-2">
              Additional Accessories
            </label>
            <p className="text-sm text-slate-500 mb-2">
              Select any accessories you'd like to add to your bike.
            </p>
            <div className="grid gap-2 grid-cols-1 sm:grid-cols-2">
              {ACCESSORY_OPTIONS.map((opt) => (
                <label
                  key={opt.value}
                  className={`flex items-center px-3 py-2 rounded-md cursor-pointer transition-colors duration-150 ${
                    form.accessories.includes(opt.value)
                      ? "bg-indigo-50 border-2 border-indigo-600"
                      : "hover:bg-slate-50 border border-slate-300"
                  }`}
                >
                  <input
                    type="checkbox"
                    className="mr-2 accent-indigo-600 focus:ring-2 focus:ring-indigo-500"
                    checked={form.accessories.includes(opt.value)}
                    onChange={() => handleAccessoryToggle(opt.value)}
                    disabled={formState === "submitting"}
                    aria-checked={form.accessories.includes(opt.value)}
                    aria-label={
                      opt.value
                        ? `Add accessory ${opt.label}`
                        : "No additional accessories"
                    }
                  />
                  <span
                    className={`text-sm font-medium ${
                      form.accessories.includes(opt.value)
                        ? "text-indigo-700"
                        : "text-slate-700"
                    }`}
                  >
                    {opt.label}
                  </span>
                </label>
              ))}
            </div>
            {touched.accessories && errors.accessories && (
              <span className="text-sm text-red-600 mt-1 block">{errors.accessories}</span>
            )}
          </div>

          {/* Details / Notes */}
          <div className="mb-4">
            <label
              htmlFor="details"
              className="block mb-1 text-base text-slate-700 font-sans font-medium"
            >
              Additional Notes <span className="text-sm text-slate-400 font-normal">(Optional)</span>
            </label>
            <textarea
              id="details"
              name="details"
              rows={3}
              className="w-full border border-slate-300 rounded-md px-3 py-2 bg-white text-slate-900 focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all duration-150"
              placeholder="Tell us about your riding style, preferences, or specific upgrades you want."
              value={form.details}
              onChange={(e) => handleInputChange("details", e.target.value)}
              disabled={formState === "submitting"}
            />
          </div>

          {/* Contact Phone */}
          <div className="mb-4">
            <label
              htmlFor="contactPhone"
              className="block mb-2 text-base text-slate-700 font-sans font-medium"
            >
              Phone Number
            </label>
            <input
              id="contactPhone"
              name="contactPhone"
              type="tel"
              className={`w-full border border-slate-300 rounded-md px-3 py-2 bg-white text-slate-900 focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all duration-150 ${
                touched.contactPhone && errors.contactPhone
                  ? "border-red-600"
                  : ""
              }`}
              placeholder="+1 234 567 8901"
              autoComplete="tel"
              value={form.contactPhone}
              onBlur={() => setTouched((t) => ({ ...t, contactPhone: true }))}
              onChange={(e) => handleInputChange("contactPhone", e.target.value)}
              disabled={formState === "submitting"}
              aria-invalid={!!(touched.contactPhone && errors.contactPhone)}
              aria-describedby={touched.contactPhone && errors.contactPhone ? "phone-error" : undefined}
            />
            {touched.contactPhone && errors.contactPhone && (
              <span
                className="text-sm text-red-600 mt-1 block"
                id="phone-error"
              >
                {errors.contactPhone}
              </span>
            )}
          </div>

          {/* Form Actions */}
          <div className="flex items-center gap-4 mt-6">
            <button
              type="submit"
              className="bg-indigo-600 hover:bg-indigo-700 text-white font-medium py-2 px-4 rounded-lg transition-colors duration-150 shadow-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none disabled:bg-indigo-400 disabled:cursor-not-allowed"
              disabled={formState === "submitting"}
            >
              {formState === "submitting" ? (
                <span className="flex items-center space-x-2">
                  <svg
                    className="animate-spin h-5 w-5 mr-1 text-white"
                    viewBox="0 0 24 24"
                    fill="none"
                  >
                    <circle
                      className="opacity-25"
                      cx="12"
                      cy="12"
                      r="10"
                      stroke="white"
                      strokeWidth="4"
                    />
                    <path
                      className="opacity-75"
                      fill="white"
                      d="M4 12a8 8 0 018-8V0C6.477 0 2 4.477 2 10h2zm2 5.291A7.962 7.962 0 014 12H2c0 3.042 1.135 5.824 3 7.938l1-1.647z"
                    />
                  </svg>
                  <span>Submitting...</span>
                </span>
              ) : (
                "Request Quote"
              )}
            </button>
            <button
              type="button"
              className="bg-slate-100 hover:bg-slate-200 text-slate-800 font-medium py-2 px-4 rounded-lg transition-colors duration-150"
              disabled={formState === "submitting"}
              onClick={() => {
                setForm({
                  desiredColor: "red",
                  accessories: [SUGGESTED_ACCESSORY],
                  details: "",
                  contactPhone: "",
                });
                setTouched({});
                setFormState("idle");
              }}
            >
              Reset
            </button>
          </div>
          {formState === "error" && errorMsg && (
            <div className="mt-4 bg-red-50 border border-red-600 rounded-lg px-3 py-2 flex items-center gap-2">
              <svg
                className="w-5 h-5 text-red-600 flex-shrink-0"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <circle cx="12" cy="12" r="10" fill="#ef4444" opacity="0.08" />
                <path
                  d="M12 8v4m0 4h.01"
                  stroke="#ef4444"
                  strokeWidth={2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <span className="text-red-600 text-sm">{errorMsg}</span>
            </div>
          )}
        </section>
      </form>
    );
  }

  return (
    <div className="max-w-2xl mx-auto p-6 space-y-6 font-sans">
      {formState === "success" ? renderSuccess() : renderForm()}
      <footer className="mt-6 text-center text-sm text-slate-400">
        Inspired by your recent feedback: <span className="italic text-slate-500">{FEEDBACK.comments}</span>
      </footer>
    </div>
  );
}"""

sample_component4 = """import React from 'react';
import { submitData } from './api';
import { 
    Button, 
    Input, 
    Card, 
    CardContent, 
    CardDescription, 
    CardFooter, 
    CardHeader, 
    CardTitle,
    Badge,
    Checkbox,
    Label,
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
    Textarea,
    Switch,
    Tabs,
    TabsContent,
    TabsList,
    TabsTrigger,
    Alert,
    AlertDescription,
    AlertTitle,
    Progress,
    Separator,
    Avatar,
    AvatarFallback,
    AvatarImage,
    Dialog,
    DialogContent,
    DialogDescription,
    DialogHeader,
    DialogTitle,
    DialogTrigger,
    Accordion,
    AccordionContent,
    AccordionItem,
    AccordionTrigger
} from '@msr-cambridge-uk/spark-ux';

export function Component() {
    const [message, setMessage] = React.useState('Hello from WebSocket4');
    const [color, setColor] = React.useState('#3498db');
    const [progress, setProgress] = React.useState(33);
    const [isChecked, setIsChecked] = React.useState(false);
    const [switchValue, setSwitchValue] = React.useState(false);
    const [selectValue, setSelectValue] = React.useState('option1');
    
    const colors = ['#e74c3c', '#2ecc71', '#f39c12', '#9b59b6', '#1abc9c', '#e67e22'];
    
    const changeColor = () => {
        const randomColor = colors[Math.floor(Math.random() * colors.length)];
        setColor(randomColor);
        setProgress(Math.floor(Math.random() * 100));
        submitData({ message, randomColor });
    };
    
    return (
        <div className="w-full max-w-6xl" style={{ minWidth: '1200px', minHeight: '1500px' }}>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 p-6">
                {/* Header Card */}
                <Card className="lg:col-span-2">
                    <CardHeader className="text-center">
                        <div className="flex items-center justify-center gap-2 mb-4">
                            <Avatar>
                                <AvatarImage src="/api/placeholder/40/40" alt="User" />
                                <AvatarFallback>WS</AvatarFallback>
                            </Avatar>
                            <Badge variant="secondary" style={{ backgroundColor: color }}>
                                WebSocket Component
                            </Badge>
                        </div>
                        <CardTitle 
                            className="text-3xl font-bold mb-2"
                            style={{ color: color }}
                        >
                            {message}
                        </CardTitle>
                        <CardDescription className="text-lg">
                            This is a comprehensive Spark-UX component showcase delivered via WebSocket!
                        </CardDescription>
                    </CardHeader>
                </Card>

                {/* Controls Card */}
                <Card>
                    <CardHeader>
                        <CardTitle>Interactive Controls</CardTitle>
                        <CardDescription>Test various input components</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4">
                        <div className="space-y-2">
                            <Label htmlFor="message-input">Message</Label>
                            <Input
                                id="message-input"
                                type="text"
                                value={message}
                                onChange={(e) => setMessage(e.target.value)}
                                placeholder="Enter a message"
                                className="w-full"
                            />
                        </div>
                        
                        <div className="space-y-2">
                            <Label htmlFor="textarea">Description</Label>
                            <Textarea
                                id="textarea"
                                placeholder="Enter a longer description here..."
                                className="min-h-[100px]"
                            />
                        </div>

                        <div className="space-y-2">
                            <Label htmlFor="select">Choose Option</Label>
                            <Select value={selectValue} onValueChange={setSelectValue}>
                                <SelectTrigger>
                                    <SelectValue placeholder="Select an option" />
                                </SelectTrigger>
                                <SelectContent>
                                    <SelectItem value="option1">Option 1</SelectItem>
                                    <SelectItem value="option2">Option 2</SelectItem>
                                    <SelectItem value="option3">Option 3</SelectItem>
                                    <SelectItem value="option4">Option 4</SelectItem>
                                </SelectContent>
                            </Select>
                        </div>

                        <div className="flex items-center space-x-2">
                            <Checkbox 
                                id="checkbox" 
                                checked={isChecked}
                                onCheckedChange={(checked) => setIsChecked(checked === true)}
                            />
                            <Label htmlFor="checkbox">Enable notifications</Label>
                        </div>

                        <div className="flex items-center space-x-2">
                            <Switch 
                                id="switch"
                                checked={switchValue}
                                onCheckedChange={setSwitchValue}
                            />
                            <Label htmlFor="switch">Dark mode</Label>
                        </div>
                    </CardContent>
                </Card>

                {/* Progress and Actions Card */}
                <Card>
                    <CardHeader>
                        <CardTitle>Progress & Actions</CardTitle>
                        <CardDescription>Monitor progress and perform actions</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4">
                        <div className="space-y-2">
                            <Label>Progress: {progress}%</Label>
                            <Progress value={progress} className="w-full" />
                        </div>

                        <Separator />

                        <div className="grid grid-cols-2 gap-2">
                            <Button 
                                onClick={changeColor}
                                style={{ 
                                    backgroundColor: color,
                                    borderColor: color
                                }}
                            >
                                Change Color
                            </Button>
                            
                            <Button variant="outline">
                                Secondary Action
                            </Button>
                            
                            <Button variant="ghost">
                                Ghost Button
                            </Button>
                            
                            <Dialog>
                                <DialogTrigger asChild>
                                    <Button variant="destructive">
                                        Open Dialog
                                    </Button>
                                </DialogTrigger>
                                <DialogContent>
                                    <DialogHeader>
                                        <DialogTitle>Dialog Title</DialogTitle>
                                        <DialogDescription>
                                            This is a dialog description with some sample content.
                                        </DialogDescription>
                                    </DialogHeader>
                                </DialogContent>
                            </Dialog>
                        </div>
                    </CardContent>
                </Card>

                {/* Alerts Card */}
                <Card className="lg:col-span-2">
                    <CardHeader>
                        <CardTitle>Status Alerts</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-4">
                        <Alert>
                            <AlertTitle>Info</AlertTitle>
                            <AlertDescription>
                                This is an informational alert with some useful information.
                            </AlertDescription>
                        </Alert>
                        
                        <Alert variant="destructive">
                            <AlertTitle>Error</AlertTitle>
                            <AlertDescription>
                                This is an error alert indicating something went wrong.
                            </AlertDescription>
                        </Alert>
                    </CardContent>
                </Card>

                {/* Tabs Card */}
                <Card className="lg:col-span-2">
                    <CardHeader>
                        <CardTitle>Tabbed Content</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <Tabs defaultValue="tab1" className="w-full">
                            <TabsList className="grid w-full grid-cols-3">
                                <TabsTrigger value="tab1">Tab One</TabsTrigger>
                                <TabsTrigger value="tab2">Tab Two</TabsTrigger>
                                <TabsTrigger value="tab3">Tab Three</TabsTrigger>
                            </TabsList>
                            <TabsContent value="tab1" className="mt-4">
                                <p>This is the content for tab one. It contains some sample text to demonstrate the tab functionality.</p>
                            </TabsContent>
                            <TabsContent value="tab2" className="mt-4">
                                <p>This is the content for tab two. Here you might find different information or controls.</p>
                            </TabsContent>
                            <TabsContent value="tab3" className="mt-4">
                                <p>This is the content for tab three. The third tab shows additional options or data.</p>
                            </TabsContent>
                        </Tabs>
                    </CardContent>
                </Card>

                {/* Accordion Card */}
                <Card className="lg:col-span-2">
                    <CardHeader>
                        <CardTitle>Expandable Sections</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <Accordion type="multiple" className="w-full">
                            <AccordionItem value="item-1">
                                <AccordionTrigger>Section One</AccordionTrigger>
                                <AccordionContent>
                                    This is the content for the first expandable section. It can contain any type of content including forms, text, or other components.
                                </AccordionContent>
                            </AccordionItem>
                            <AccordionItem value="item-2">
                                <AccordionTrigger>Section Two</AccordionTrigger>
                                <AccordionContent>
                                    The second section contains different information. You can expand multiple sections at once in this accordion.
                                </AccordionContent>
                            </AccordionItem>
                            <AccordionItem value="item-3">
                                <AccordionTrigger>Section Three</AccordionTrigger>
                                <AccordionContent>
                                    The third section demonstrates how accordions can be used to organize large amounts of content in a compact space.
                                </AccordionContent>
                            </AccordionItem>
                        </Accordion>
                    </CardContent>
                </Card>
            </div>

            <CardFooter className="text-center mt-6">
                <p className="text-sm text-muted-foreground w-full">
                    Comprehensive Spark-UX component showcase - Built with love ❤️
                </p>
            </CardFooter>
        </div>
    );
}"""

# ───────────────────────── helpers ──────────────────────────

SCREEN_DIR = Path("screenshots")
SCREEN_DIR.mkdir(exist_ok=True)


def ss_path(guid: str, stage: str, element_suffix: str = "") -> Path:
    if element_suffix:
        return SCREEN_DIR / f"{guid}_{stage}_{element_suffix}.png"
    return SCREEN_DIR / f"{guid}_{stage}.png"


async def save_json(data: dict, filename: str) -> None:
    """(Optional) persist each WS request/response for debugging."""
    async with aiofiles.open(filename, "w") as fp:
        await fp.write(json.dumps(data, indent=2))


# ────────────────────── main worker coroutine ──────────────────────


async def run_code_block(
    code_payload: str,
    *,
    browser,
    ws_url: str = "ws://localhost:8765",
    navigate_url: str = "http://localhost:5173",
    semaphore: asyncio.Semaphore | None = None,
) -> None:
    """
    One unit of work: send runCode → open page → wait for 'loaded' → screenshots.
    A new *context* (profile) is created for isolation.
    """
    if semaphore is None:
        semaphore = asyncio.Semaphore()  # dummy unlimited

    async with semaphore:
        guid = str(uuid.uuid4())

        # 2️⃣  Browser context & page ---------------------------------------------
        context = await browser.new_context()
        page: Page = await context.new_page()

        # console 'loaded' detector
        loaded_event = asyncio.Event()

        def _console_listener(msg):
            print(f"Console: {msg.type} - {msg.text}")
            if msg.type == "log" and msg.text == "WebSocket connected successfully":
                loaded_event.set()

        page.on("console", _console_listener)

        # 3️⃣  Navigate with GUID in URL & wait -----------------------------------
        navigate_url_with_guid = f"{navigate_url}?guid={guid}"
        await page.goto(navigate_url_with_guid)
        await asyncio.wait_for(loaded_event.wait(), timeout=15)

        # 4️⃣  Screenshot before any changes --------------------------------------
        await page.screenshot(path=ss_path(guid, "before"))

        # Take screenshot of component-container element if it exists
        try:
            component_container = page.locator("#component-container")
            if await component_container.count() > 0:
                await component_container.screenshot(
                    path=ss_path(guid, "before", "component-container")
                )
        except Exception as e:
            print(f"Could not screenshot component-container before: {e}")

        # 1️⃣  Send WebSocket message with target GUID ----------------------------
        async with websockets.connect(f"{ws_url}/client/sender") as ws:
            msg = {
                "type": "runReactComponent",
                "appCode": code_payload,
                "targetGuid": guid,  # Target the specific client
            }
            await ws.send(json.dumps(msg))
            await save_json(msg, f"ws_{guid}_request.json")

        # console 'loaded' detector for component loading
        loaded_event = asyncio.Event()

        def _console_listener2(msg):
            print(f"Console: {msg.type} - {msg.text}")
            if msg.type == "log" and msg.text == "loaded":
                loaded_event.set()

        page.on("console", _console_listener2)

        await asyncio.wait_for(loaded_event.wait(), timeout=15)

        # 📸 Screenshot after component loaded ------------------------------------
        await page.screenshot(path=ss_path(guid, "loaded"))

        # Take screenshot of component-container element if it exists
        try:
            component_container = page.locator("#component-container")
            if await component_container.count() > 0:
                await component_container.screenshot(
                    path=ss_path(guid, "loaded", "component-container")
                )
        except Exception as e:
            print(f"Could not screenshot component-container loaded: {e}")

        # get aria snapshot and print it
        snapshot = await page.locator("body").aria_snapshot()
        print(f"ARIA Snapshot for {guid}:")
        print(snapshot)

        # using the LLM, generate playwright code that interacts with the page, and then eval it,
        # the LLM should generate a function that takes a page as input and uses async api, like

        global_vars = {"Page": Page}
        # Better approach: compile and eval the async function, then call it
        code_to_compile = """
async def interact_with_page(page: Page):
    # Example interaction code generated by LLM
    await page.click("button:has-text('Change Color')")
"""

        # Compile and execute the function definition
        exec(compile(code_to_compile, "<string>", "exec"), global_vars)

        # Now call the function and await it
        await global_vars["interact_with_page"](page)

        # Read values from localStorage
        client_guid_from_storage = await page.evaluate(
            "() => localStorage.getItem('userState')"
        )

        print(f"Client GUID from localStorage: {client_guid_from_storage}")

        # # 5️⃣  🧪 Sample UI modifications (replace with real actions) -------------
        # await page.fill("#username", "test‑user")
        # await page.click("button#login")
        # await page.evaluate(
        #     "() => { document.body.style.border = '5px solid crimson'; }"
        # )

        # 6️⃣  Screenshot after changes -------------------------------------------
        await page.screenshot(path=ss_path(guid, "after"))

        # Take screenshot of component-container element if it exists
        try:
            component_container = page.locator("#component-container")
            if await component_container.count() > 0:
                await component_container.screenshot(
                    path=ss_path(guid, "after", "component-container")
                )
        except Exception as e:
            print(f"Could not screenshot component-container after: {e}")

        await context.close()


# ───────────────────── orchestrator (entry‑point) ─────────────────────


async def run_all(code_blocks: Iterable[str], *, max_parallel: int = 8) -> None:
    """
    Kick off all blocks with at most `max_parallel` contexts running at once.
    """
    sem = asyncio.Semaphore(max_parallel)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        tasks = [
            asyncio.create_task(run_code_block(cb, browser=browser, semaphore=sem))
            for cb in code_blocks
        ]
        # wait for every block, gathering exceptions for inspection
        results = await asyncio.gather(*tasks, return_exceptions=True)

        await browser.close()

    # any errors?
    errs = [r for r in results if isinstance(r, Exception)]
    print(results)
    if errs:
        print(f"{len(errs)} block(s) failed:")
        for e in errs:
            print(" •", e)


# ──────────────────────── CLI invocation ─────────────────────────────

if __name__ == "__main__":
    # Define any number of arbitrary Python snippets to send as 'code'
    CODE_BLOCKS = [
        sample_component1,
        sample_component2,
        sample_component3,
        sample_component4,
    ]

    try:
        asyncio.run(run_all(CODE_BLOCKS, max_parallel=4))
        print("✅ All blocks finished.")
    except KeyboardInterrupt:
        print("⏹  Interrupted by user.")
