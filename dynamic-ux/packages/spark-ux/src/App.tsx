import { useState } from "react";
import { useForm } from "react-hook-form";
import { AlertCircle, ChevronDown, Heart, Info, Mail, Plus, Settings, Star, User } from "lucide-react";

// Import all UI components
import {
    Accordion, AccordionContent, AccordionItem, AccordionTrigger,
    AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
    Alert, AlertDescription, AlertTitle,
    AspectRatio,
    Avatar, AvatarFallback, AvatarImage,
    Badge,
    Breadcrumb, BreadcrumbEllipsis, BreadcrumbItem, BreadcrumbLink, BreadcrumbList, BreadcrumbPage, BreadcrumbSeparator,
    Button,
    Calendar,
    Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle,
    Carousel, CarouselContent, CarouselItem, CarouselNext, CarouselPrevious,
    ChartContainer, ChartTooltip, ChartTooltipContent,
    Checkbox,
    Collapsible, CollapsibleContent, CollapsibleTrigger,
    Command, CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator, CommandShortcut,
    ContextMenu, ContextMenuContent, ContextMenuItem, ContextMenuTrigger,
    Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger,
    Drawer, DrawerClose, DrawerContent, DrawerDescription, DrawerFooter, DrawerHeader, DrawerTitle, DrawerTrigger,
    DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger,
    Form, FormControl, FormDescription, FormField, FormItem, FormLabel, FormMessage,
    HoverCard, HoverCardContent, HoverCardTrigger,
    InputOTP, InputOTPGroup, InputOTPSeparator, InputOTPSlot,
    Input,
    Label,
    Menubar, MenubarContent, MenubarItem, MenubarMenu, MenubarSeparator, MenubarTrigger,
    NavigationMenu, NavigationMenuContent, NavigationMenuItem, NavigationMenuLink, NavigationMenuList, NavigationMenuTrigger,
    Pagination, PaginationContent, PaginationEllipsis, PaginationItem, PaginationLink, PaginationNext, PaginationPrevious,
    Popover, PopoverContent, PopoverTrigger,
    Progress,
    RadioGroup, RadioGroupItem,
    ResizableHandle, ResizablePanel, ResizablePanelGroup,
    ScrollArea,
    Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
    Separator,
    Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle, SheetTrigger,
    Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupContent, SidebarGroupLabel, SidebarHeader, SidebarMenu, SidebarMenuButton, SidebarMenuItem, SidebarProvider, SidebarTrigger,
    Skeleton,
    Slider,
    Switch,
    Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow,
    Tabs, TabsContent, TabsList, TabsTrigger,
    Textarea,
    ToggleGroup, ToggleGroupItem,
    Toggle,
    Tooltip, TooltipContent, TooltipProvider, TooltipTrigger
} from "./exports";

export default function App() {
    const [date, setDate] = useState<Date | undefined>(new Date());
    const [progress] = useState(33);
    const [sliderValue, setSliderValue] = useState([33]);
    const [open, setOpen] = useState(false);
    const form = useForm();

    const navigationItems = [
        { id: "buttons", label: "Buttons", icon: Settings },
        { id: "inputs", label: "Inputs & Forms", icon: Mail },
        { id: "cards", label: "Cards & Layout", icon: Settings },
        { id: "badges", label: "Badges & Avatars", icon: User },
        { id: "alerts", label: "Alerts", icon: Info },
        { id: "navigation", label: "Navigation", icon: Settings },
        { id: "toggles", label: "Toggles", icon: Settings },
        { id: "interactive", label: "Interactive", icon: Settings },
        { id: "collapsible", label: "Collapsible", icon: Settings },
        { id: "table", label: "Table", icon: Settings },
        { id: "misc", label: "Miscellaneous", icon: Settings },
        { id: "command", label: "Command", icon: Settings },
    ];

    const scrollToSection = (sectionId: string) => {
        const element = document.getElementById(sectionId);
        if (element) {
            element.scrollIntoView({ behavior: 'smooth' });
        }
    };

    return (
        <TooltipProvider>
            <SidebarProvider>
                <div className="min-h-screen flex w-full">
                    <Sidebar>
                        <SidebarHeader>
                            <div className="p-4">
                                <h3 className="text-lg font-semibold">Spark UI</h3>
                                <p className="text-sm text-muted-foreground">Component Demo</p>
                            </div>
                        </SidebarHeader>
                        <SidebarContent>
                            <SidebarGroup>
                                <SidebarGroupLabel>Components</SidebarGroupLabel>
                                <SidebarGroupContent>
                                    <SidebarMenu>
                                        {navigationItems.map((item) => (
                                            <SidebarMenuItem key={item.id}>
                                                <SidebarMenuButton onClick={() => scrollToSection(item.id)}>
                                                    <item.icon className="h-4 w-4" />
                                                    <span>{item.label}</span>
                                                </SidebarMenuButton>
                                            </SidebarMenuItem>
                                        ))}
                                    </SidebarMenu>
                                </SidebarGroupContent>
                            </SidebarGroup>
                        </SidebarContent>
                        <SidebarFooter>
                            <div className="p-4">
                                <Button variant="ghost" size="sm" className="w-full">
                                    <User className="h-4 w-4 mr-2" />
                                    Profile
                                </Button>
                            </div>
                        </SidebarFooter>
                    </Sidebar>
                    
                    <div className="flex-1 flex flex-col">
                        <header className="border-b bg-background">
                            <div className="flex items-center gap-4 p-4">
                                <SidebarTrigger />
                                <div className="flex-1">
                                    <h1 className="text-2xl font-bold">Spark UI Component Demo</h1>
                                    <p className="text-muted-foreground">
                                        A comprehensive showcase of all available UI components
                                    </p>
                                </div>
                            </div>
                        </header>
                        
                        <main className="flex-1 overflow-auto">
                            <div className="container mx-auto p-8">
                                <div className="space-y-16">
                                    {/* Buttons Section */}
                                    <section id="buttons">
                                        <h2 className="text-2xl font-semibold mb-6">Buttons</h2>
                                        <div className="flex flex-wrap gap-4">
                                            <Button>Default</Button>
                                            <Button variant="destructive">Destructive</Button>
                                            <Button variant="outline">Outline</Button>
                                            <Button variant="secondary">Secondary</Button>
                                            <Button variant="ghost">Ghost</Button>
                                            <Button variant="link">Link</Button>
                                            <Button size="sm">Small</Button>
                                            <Button size="lg">Large</Button>
                                            <Button size="icon">
                                                <Plus className="h-4 w-4" />
                                            </Button>
                                            <Button disabled>Disabled</Button>
                                        </div>
                                    </section>

                        {/* Inputs Section */}
                        <section id="inputs">
                            <h2 className="text-2xl font-semibold mb-6">Inputs & Forms</h2>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                <div className="space-y-4">
                                    <div>
                                        <Label htmlFor="email">Email</Label>
                                        <Input type="email" placeholder="Enter your email" id="email" />
                                    </div>
                                    <div>
                                        <Label htmlFor="password">Password</Label>
                                        <Input type="password" placeholder="Enter your password" id="password" />
                                    </div>
                                    <div>
                                        <Label htmlFor="message">Message</Label>
                                        <Textarea placeholder="Type your message here." id="message" />
                                    </div>
                                    <div className="flex items-center space-x-2">
                                        <Checkbox id="terms" />
                                        <Label htmlFor="terms">Accept terms and conditions</Label>
                                    </div>
                                    <div className="flex items-center space-x-2">
                                        <Switch id="airplane-mode" />
                                        <Label htmlFor="airplane-mode">Airplane Mode</Label>
                                    </div>
                                </div>
                                <div className="space-y-4">
                                    <div>
                                        <Label>Radio Group</Label>
                                        <RadioGroup defaultValue="option-one">
                                            <div className="flex items-center space-x-2">
                                                <RadioGroupItem value="option-one" id="option-one" />
                                                <Label htmlFor="option-one">Option One</Label>
                                            </div>
                                            <div className="flex items-center space-x-2">
                                                <RadioGroupItem value="option-two" id="option-two" />
                                                <Label htmlFor="option-two">Option Two</Label>
                                            </div>
                                        </RadioGroup>
                                    </div>
                                    <div>
                                        <Label>Select</Label>
                                        <Select>
                                            <SelectTrigger>
                                                <SelectValue placeholder="Select a fruit" />
                                            </SelectTrigger>
                                            <SelectContent>
                                                <SelectItem value="apple">Apple</SelectItem>
                                                <SelectItem value="banana">Banana</SelectItem>
                                                <SelectItem value="orange">Orange</SelectItem>
                                            </SelectContent>
                                        </Select>
                                    </div>
                                    <div>
                                        <Label>OTP Input</Label>
                                        <InputOTP maxLength={6}>
                                            <InputOTPGroup>
                                                <InputOTPSlot index={0} />
                                                <InputOTPSlot index={1} />
                                                <InputOTPSlot index={2} />
                                            </InputOTPGroup>
                                            <InputOTPSeparator />
                                            <InputOTPGroup>
                                                <InputOTPSlot index={3} />
                                                <InputOTPSlot index={4} />
                                                <InputOTPSlot index={5} />
                                            </InputOTPGroup>
                                        </InputOTP>
                                    </div>
                                    <div>
                                        <Label>Slider</Label>
                                        <Slider
                                            value={sliderValue}
                                            onValueChange={setSliderValue}
                                            max={100}
                                            step={1}
                                            className="mt-2"
                                        />
                                        <p className="text-sm text-muted-foreground mt-1">Value: {sliderValue[0]}</p>
                                    </div>
                                </div>
                            </div>
                        </section>

                        {/* Cards & Layout */}
                        <section id="cards">
                            <h2 className="text-2xl font-semibold mb-6">Cards & Layout</h2>
                            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                                <Card>
                                    <CardHeader>
                                        <CardTitle>Card Title</CardTitle>
                                        <CardDescription>Card description goes here</CardDescription>
                                    </CardHeader>
                                    <CardContent>
                                        <p>This is the card content area.</p>
                                    </CardContent>
                                    <CardFooter>
                                        <Button>Action</Button>
                                    </CardFooter>
                                </Card>
                                <Card>
                                    <AspectRatio ratio={16 / 9}>
                                        <div className="bg-muted rounded-md flex items-center justify-center">
                                            <p className="text-muted-foreground">16:9 Aspect Ratio</p>
                                        </div>
                                    </AspectRatio>
                                </Card>
                                <Card>
                                    <CardHeader>
                                        <CardTitle>Progress Example</CardTitle>
                                    </CardHeader>
                                    <CardContent>
                                        <Progress value={progress} className="mb-2" />
                                        <p className="text-sm text-muted-foreground">{progress}% complete</p>
                                    </CardContent>
                                </Card>
                            </div>
                        </section>

                        {/* Badges & Avatars */}
                        <section id="badges">
                            <h2 className="text-2xl font-semibold mb-6">Badges & Avatars</h2>
                            <div className="space-y-4">
                                <div className="flex flex-wrap gap-2">
                                    <Badge>Default</Badge>
                                    <Badge variant="secondary">Secondary</Badge>
                                    <Badge variant="destructive">Destructive</Badge>
                                    <Badge variant="outline">Outline</Badge>
                                </div>
                                <div className="flex items-center space-x-4">
                                    <Avatar>
                                        <AvatarImage src="https://github.com/shadcn.png" alt="@shadcn" />
                                        <AvatarFallback>CN</AvatarFallback>
                                    </Avatar>
                                    <Avatar>
                                        <AvatarFallback>JD</AvatarFallback>
                                    </Avatar>
                                    <Avatar>
                                        <AvatarFallback>
                                            <User className="h-4 w-4" />
                                        </AvatarFallback>
                                    </Avatar>
                                </div>
                            </div>
                        </section>

                        {/* Alerts */}
                        <section id="alerts">
                            <h2 className="text-2xl font-semibold mb-6">Alerts</h2>
                            <div className="space-y-4">
                                <Alert>
                                    <Info className="h-4 w-4" />
                                    <AlertTitle>Info</AlertTitle>
                                    <AlertDescription>This is an informational alert message.</AlertDescription>
                                </Alert>
                                <Alert variant="destructive">
                                    <AlertCircle className="h-4 w-4" />
                                    <AlertTitle>Error</AlertTitle>
                                    <AlertDescription>Something went wrong. Please try again.</AlertDescription>
                                </Alert>
                            </div>
                        </section>

                        {/* Navigation */}
                        <section id="navigation">
                            <h2 className="text-2xl font-semibold mb-6">Navigation</h2>
                            <div className="space-y-6">
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Breadcrumb</h3>
                                    <Breadcrumb>
                                        <BreadcrumbList>
                                            <BreadcrumbItem>
                                                <BreadcrumbLink href="/">Home</BreadcrumbLink>
                                            </BreadcrumbItem>
                                            <BreadcrumbSeparator />
                                            <BreadcrumbItem>
                                                <BreadcrumbLink href="/components">Components</BreadcrumbLink>
                                            </BreadcrumbItem>
                                            <BreadcrumbSeparator />
                                            <BreadcrumbEllipsis />
                                            <BreadcrumbSeparator />
                                            <BreadcrumbItem>
                                                <BreadcrumbPage>Breadcrumb</BreadcrumbPage>
                                            </BreadcrumbItem>
                                        </BreadcrumbList>
                                    </Breadcrumb>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Navigation Menu</h3>
                                    <NavigationMenu>
                                        <NavigationMenuList>
                                            <NavigationMenuItem>
                                                <NavigationMenuTrigger>Getting started</NavigationMenuTrigger>
                                                <NavigationMenuContent>
                                                    <div className="grid gap-3 p-6 md:w-[400px] lg:w-[500px] lg:grid-cols-[.75fr_1fr]">
                                                        <div className="row-span-3">
                                                            <NavigationMenuLink asChild>
                                                                <a
                                                                    className="flex h-full w-full select-none flex-col justify-end rounded-md bg-gradient-to-b from-muted/50 to-muted p-6 no-underline outline-none focus:shadow-md"
                                                                    href="/"
                                                                >
                                                                    <div className="mb-2 mt-4 text-lg font-medium">
                                                                        Spark UI
                                                                    </div>
                                                                    <p className="text-sm leading-tight text-muted-foreground">
                                                                        Beautifully designed components built with Radix
                                                                        UI and Tailwind CSS.
                                                                    </p>
                                                                </a>
                                                            </NavigationMenuLink>
                                                        </div>
                                                    </div>
                                                </NavigationMenuContent>
                                            </NavigationMenuItem>
                                            <NavigationMenuItem>
                                                <NavigationMenuLink href="/docs">Documentation</NavigationMenuLink>
                                            </NavigationMenuItem>
                                        </NavigationMenuList>
                                    </NavigationMenu>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Menubar</h3>
                                    <Menubar>
                                        <MenubarMenu>
                                            <MenubarTrigger>File</MenubarTrigger>
                                            <MenubarContent>
                                                <MenubarItem>
                                                    New Tab <CommandShortcut>⌘T</CommandShortcut>
                                                </MenubarItem>
                                                <MenubarItem>
                                                    New Window <CommandShortcut>⌘N</CommandShortcut>
                                                </MenubarItem>
                                                <MenubarSeparator />
                                                <MenubarItem>Share</MenubarItem>
                                                <MenubarSeparator />
                                                <MenubarItem>Print</MenubarItem>
                                            </MenubarContent>
                                        </MenubarMenu>
                                        <MenubarMenu>
                                            <MenubarTrigger>Edit</MenubarTrigger>
                                            <MenubarContent>
                                                <MenubarItem>
                                                    Undo <CommandShortcut>⌘Z</CommandShortcut>
                                                </MenubarItem>
                                                <MenubarItem>
                                                    Redo <CommandShortcut>⇧⌘Z</CommandShortcut>
                                                </MenubarItem>
                                                <MenubarSeparator />
                                                <MenubarItem>Find</MenubarItem>
                                            </MenubarContent>
                                        </MenubarMenu>
                                    </Menubar>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Tabs</h3>
                                    <Tabs defaultValue="account" className="w-[400px]">
                                        <TabsList>
                                            <TabsTrigger value="account">Account</TabsTrigger>
                                            <TabsTrigger value="password">Password</TabsTrigger>
                                        </TabsList>
                                        <TabsContent value="account">
                                            <p>Make changes to your account here.</p>
                                        </TabsContent>
                                        <TabsContent value="password">
                                            <p>Change your password here.</p>
                                        </TabsContent>
                                    </Tabs>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Pagination</h3>
                                    <Pagination>
                                        <PaginationContent>
                                            <PaginationItem>
                                                <PaginationPrevious href="#" />
                                            </PaginationItem>
                                            <PaginationItem>
                                                <PaginationLink href="#">1</PaginationLink>
                                            </PaginationItem>
                                            <PaginationItem>
                                                <PaginationLink href="#" isActive>
                                                    2
                                                </PaginationLink>
                                            </PaginationItem>
                                            <PaginationItem>
                                                <PaginationLink href="#">3</PaginationLink>
                                            </PaginationItem>
                                            <PaginationItem>
                                                <PaginationEllipsis />
                                            </PaginationItem>
                                            <PaginationItem>
                                                <PaginationNext href="#" />
                                            </PaginationItem>
                                        </PaginationContent>
                                    </Pagination>
                                </div>
                            </div>
                        </section>

                        {/* Toggles */}
                        <section id="toggles">
                            <h2 className="text-2xl font-semibold mb-6">Toggles</h2>
                            <div className="space-y-4">
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Toggle</h3>
                                    <div className="flex items-center space-x-2">
                                        <Toggle aria-label="Toggle italic">
                                            <Star className="h-4 w-4" />
                                        </Toggle>
                                        <Toggle aria-label="Toggle bold" pressed>
                                            <Heart className="h-4 w-4" />
                                        </Toggle>
                                    </div>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Toggle Group</h3>
                                    <ToggleGroup type="multiple">
                                        <ToggleGroupItem value="bold" aria-label="Toggle bold">
                                            <strong>B</strong>
                                        </ToggleGroupItem>
                                        <ToggleGroupItem value="italic" aria-label="Toggle italic">
                                            <em>I</em>
                                        </ToggleGroupItem>
                                        <ToggleGroupItem value="underline" aria-label="Toggle underline">
                                            <u>U</u>
                                        </ToggleGroupItem>
                                    </ToggleGroup>
                                </div>
                            </div>
                        </section>

                        {/* Interactive Elements */}
                        <section id="interactive">
                            <h2 className="text-2xl font-semibold mb-6">Interactive Elements</h2>
                            <div className="flex flex-wrap gap-4 mb-6">
                                <Dialog>
                                    <DialogTrigger asChild>
                                        <Button variant="outline">Open Dialog</Button>
                                    </DialogTrigger>
                                    <DialogContent>
                                        <DialogHeader>
                                            <DialogTitle>Are you absolutely sure?</DialogTitle>
                                            <DialogDescription>
                                                This action cannot be undone. This will permanently delete your account
                                                and remove your data from our servers.
                                            </DialogDescription>
                                        </DialogHeader>
                                        <DialogFooter>
                                            <Button type="submit">Confirm</Button>
                                        </DialogFooter>
                                    </DialogContent>
                                </Dialog>

                                <AlertDialog>
                                    <AlertDialogTrigger asChild>
                                        <Button variant="outline">Open Alert</Button>
                                    </AlertDialogTrigger>
                                    <AlertDialogContent>
                                        <AlertDialogHeader>
                                            <AlertDialogTitle>Are you absolutely sure?</AlertDialogTitle>
                                            <AlertDialogDescription>
                                                This action cannot be undone. This will permanently delete your account
                                                and remove your data from our servers.
                                            </AlertDialogDescription>
                                        </AlertDialogHeader>
                                        <AlertDialogFooter>
                                            <AlertDialogCancel>Cancel</AlertDialogCancel>
                                            <AlertDialogAction>Continue</AlertDialogAction>
                                        </AlertDialogFooter>
                                    </AlertDialogContent>
                                </AlertDialog>

                                <Drawer>
                                    <DrawerTrigger asChild>
                                        <Button variant="outline">Open Drawer</Button>
                                    </DrawerTrigger>
                                    <DrawerContent>
                                        <DrawerHeader>
                                            <DrawerTitle>Edit profile</DrawerTitle>
                                            <DrawerDescription>
                                                Make changes to your profile here. Click save when you&apos;re done.
                                            </DrawerDescription>
                                        </DrawerHeader>
                                        <div className="p-4">
                                            <div className="grid gap-4">
                                                <div className="grid grid-cols-4 items-center gap-4">
                                                    <Label htmlFor="drawer-name" className="text-right">
                                                        Name
                                                    </Label>
                                                    <Input
                                                        id="drawer-name"
                                                        value="Pedro Duarte"
                                                        className="col-span-3"
                                                    />
                                                </div>
                                            </div>
                                        </div>
                                        <DrawerFooter>
                                            <Button type="submit">Save changes</Button>
                                            <DrawerClose asChild>
                                                <Button variant="outline">Cancel</Button>
                                            </DrawerClose>
                                        </DrawerFooter>
                                    </DrawerContent>
                                </Drawer>

                                <Sheet>
                                    <SheetTrigger asChild>
                                        <Button variant="outline">Open Sheet</Button>
                                    </SheetTrigger>
                                    <SheetContent>
                                        <SheetHeader>
                                            <SheetTitle>Edit profile</SheetTitle>
                                            <SheetDescription>
                                                Make changes to your profile here. Click save when you&apos;re done.
                                            </SheetDescription>
                                        </SheetHeader>
                                        <div className="grid gap-4 py-4">
                                            <div className="grid grid-cols-4 items-center gap-4">
                                                <Label htmlFor="name" className="text-right">
                                                    Name
                                                </Label>
                                                <Input id="name" value="Pedro Duarte" className="col-span-3" />
                                            </div>
                                        </div>
                                        <SheetFooter>
                                            <Button type="submit">Save changes</Button>
                                        </SheetFooter>
                                    </SheetContent>
                                </Sheet>

                                <Popover>
                                    <PopoverTrigger asChild>
                                        <Button variant="outline">Open Popover</Button>
                                    </PopoverTrigger>
                                    <PopoverContent className="w-80">
                                        <div className="grid gap-4">
                                            <div className="space-y-2">
                                                <h4 className="font-medium leading-none">Dimensions</h4>
                                                <p className="text-sm text-muted-foreground">
                                                    Set the dimensions for the layer.
                                                </p>
                                            </div>
                                            <div className="grid gap-2">
                                                <div className="grid grid-cols-3 items-center gap-4">
                                                    <Label htmlFor="width">Width</Label>
                                                    <Input id="width" defaultValue="100%" className="col-span-2 h-8" />
                                                </div>
                                            </div>
                                        </div>
                                    </PopoverContent>
                                </Popover>

                                <DropdownMenu>
                                    <DropdownMenuTrigger asChild>
                                        <Button variant="outline">Open Menu</Button>
                                    </DropdownMenuTrigger>
                                    <DropdownMenuContent>
                                        <DropdownMenuLabel>My Account</DropdownMenuLabel>
                                        <DropdownMenuSeparator />
                                        <DropdownMenuItem>Profile</DropdownMenuItem>
                                        <DropdownMenuItem>Billing</DropdownMenuItem>
                                        <DropdownMenuItem>Team</DropdownMenuItem>
                                        <DropdownMenuItem>Subscription</DropdownMenuItem>
                                    </DropdownMenuContent>
                                </DropdownMenu>

                                <Tooltip>
                                    <TooltipTrigger asChild>
                                        <Button variant="outline">Hover me</Button>
                                    </TooltipTrigger>
                                    <TooltipContent>
                                        <p>Add to library</p>
                                    </TooltipContent>
                                </Tooltip>

                                <HoverCard>
                                    <HoverCardTrigger asChild>
                                        <Button variant="link">@nextjs</Button>
                                    </HoverCardTrigger>
                                    <HoverCardContent className="w-80">
                                        <div className="flex justify-between space-x-4">
                                            <Avatar>
                                                <AvatarImage src="https://github.com/vercel.png" />
                                                <AvatarFallback>VC</AvatarFallback>
                                            </Avatar>
                                            <div className="space-y-1">
                                                <h4 className="text-sm font-semibold">@nextjs</h4>
                                                <p className="text-sm">
                                                    The React Framework – created and maintained by @vercel.
                                                </p>
                                                <div className="flex items-center pt-2">
                                                    <span className="text-xs text-muted-foreground">
                                                        Joined December 2021
                                                    </span>
                                                </div>
                                            </div>
                                        </div>
                                    </HoverCardContent>
                                </HoverCard>

                                <ContextMenu>
                                    <ContextMenuTrigger asChild>
                                        <Button variant="outline">Right-click me</Button>
                                    </ContextMenuTrigger>
                                    <ContextMenuContent>
                                        <ContextMenuItem>Back</ContextMenuItem>
                                        <ContextMenuItem>Forward</ContextMenuItem>
                                        <ContextMenuItem>Reload</ContextMenuItem>
                                    </ContextMenuContent>
                                </ContextMenu>

                                <Button variant="outline" onClick={() => setOpen(true)}>
                                    Open Command
                                </Button>
                            </div>

                            <CommandDialog open={open} onOpenChange={setOpen}>
                                <CommandInput placeholder="Type a command or search..." />
                                <CommandList>
                                    <CommandEmpty>No results found.</CommandEmpty>
                                    <CommandGroup heading="Suggestions">
                                        <CommandItem>
                                            <Mail className="mr-2 h-4 w-4" />
                                            <span>Mail</span>
                                        </CommandItem>
                                        <CommandItem>
                                            <Settings className="mr-2 h-4 w-4" />
                                            <span>Settings</span>
                                        </CommandItem>
                                        <CommandItem>
                                            <User className="mr-2 h-4 w-4" />
                                            <span>Profile</span>
                                        </CommandItem>
                                    </CommandGroup>
                                    <CommandSeparator />
                                    <CommandGroup heading="Settings">
                                        <CommandItem>
                                            Profile
                                            <CommandShortcut>⌘P</CommandShortcut>
                                        </CommandItem>
                                        <CommandItem>
                                            Billing
                                            <CommandShortcut>⌘B</CommandShortcut>
                                        </CommandItem>
                                        <CommandItem>
                                            Settings
                                            <CommandShortcut>⌘S</CommandShortcut>
                                        </CommandItem>
                                    </CommandGroup>
                                </CommandList>
                            </CommandDialog>
                        </section>

                        {/* Collapsible & Accordion */}
                        <section id="collapsible">
                            <h2 className="text-2xl font-semibold mb-6">Collapsible & Accordion</h2>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Collapsible</h3>
                                    <Collapsible>
                                        <CollapsibleTrigger asChild>
                                            <Button variant="ghost" className="w-full justify-between">
                                                Can I use this in my project?
                                                <ChevronDown className="h-4 w-4" />
                                            </Button>
                                        </CollapsibleTrigger>
                                        <CollapsibleContent className="space-y-2 pt-2">
                                            <div className="rounded-md border px-4 py-3 text-sm">
                                                Yes. Free to use for personal and commercial projects.
                                            </div>
                                        </CollapsibleContent>
                                    </Collapsible>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Accordion</h3>
                                    <Accordion type="single" collapsible className="w-full">
                                        <AccordionItem value="item-1">
                                            <AccordionTrigger>Is it accessible?</AccordionTrigger>
                                            <AccordionContent>
                                                Yes. It adheres to the WAI-ARIA design pattern.
                                            </AccordionContent>
                                        </AccordionItem>
                                        <AccordionItem value="item-2">
                                            <AccordionTrigger>Is it styled?</AccordionTrigger>
                                            <AccordionContent>
                                                Yes. It comes with default styles that matches the other
                                                components&apos; aesthetic.
                                            </AccordionContent>
                                        </AccordionItem>
                                    </Accordion>
                                </div>
                            </div>
                        </section>

                        {/* Table */}
                        <section id="table">
                            <h2 className="text-2xl font-semibold mb-6">Table</h2>
                            <div className="rounded-md border">
                                <Table>
                                    <TableCaption>A list of your recent invoices.</TableCaption>
                                    <TableHeader>
                                        <TableRow>
                                            <TableHead className="w-[100px]">Invoice</TableHead>
                                            <TableHead>Status</TableHead>
                                            <TableHead>Method</TableHead>
                                            <TableHead className="text-right">Amount</TableHead>
                                        </TableRow>
                                    </TableHeader>
                                    <TableBody>
                                        <TableRow>
                                            <TableCell className="font-medium">INV001</TableCell>
                                            <TableCell>Paid</TableCell>
                                            <TableCell>Credit Card</TableCell>
                                            <TableCell className="text-right">$250.00</TableCell>
                                        </TableRow>
                                        <TableRow>
                                            <TableCell className="font-medium">INV002</TableCell>
                                            <TableCell>Pending</TableCell>
                                            <TableCell>PayPal</TableCell>
                                            <TableCell className="text-right">$150.00</TableCell>
                                        </TableRow>
                                    </TableBody>
                                </Table>
                            </div>
                        </section>

                        {/* Misc Components */}
                        <section id="misc">
                            <h2 className="text-2xl font-semibold mb-6">Miscellaneous</h2>
                            <div className="space-y-6">
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Calendar</h3>
                                    <Calendar
                                        mode="single"
                                        selected={date}
                                        onSelect={setDate}
                                        className="rounded-md border w-fit"
                                    />
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Carousel</h3>
                                    <Carousel className="w-full max-w-xs">
                                        <CarouselContent>
                                            {Array.from({ length: 5 }, (_, index) => (
                                                <CarouselItem key={index}>
                                                    <div className="p-1">
                                                        <Card>
                                                            <CardContent className="flex aspect-square items-center justify-center p-6">
                                                                <span className="text-4xl font-semibold">
                                                                    {index + 1}
                                                                </span>
                                                            </CardContent>
                                                        </Card>
                                                    </div>
                                                </CarouselItem>
                                            ))}
                                        </CarouselContent>
                                        <CarouselPrevious />
                                        <CarouselNext />
                                    </Carousel>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Chart</h3>
                                    <ChartContainer
                                        config={{
                                            desktop: {
                                                label: "Desktop",
                                                color: "hsl(var(--chart-1))",
                                            },
                                        }}
                                        className="min-h-[200px] w-full"
                                    >
                                        <div className="flex items-center justify-center h-[200px] border rounded-lg">
                                            <p className="text-muted-foreground">Chart placeholder</p>
                                            <ChartTooltip content={<ChartTooltipContent />} />
                                        </div>
                                    </ChartContainer>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Resizable Panels</h3>
                                    <ResizablePanelGroup direction="horizontal" className="rounded-lg border">
                                        <ResizablePanel defaultSize={50}>
                                            <div className="flex h-[200px] items-center justify-center p-6">
                                                <span className="font-semibold">One</span>
                                            </div>
                                        </ResizablePanel>
                                        <ResizableHandle />
                                        <ResizablePanel defaultSize={50}>
                                            <ResizablePanelGroup direction="vertical">
                                                <ResizablePanel defaultSize={25}>
                                                    <div className="flex h-full items-center justify-center p-6">
                                                        <span className="font-semibold">Two</span>
                                                    </div>
                                                </ResizablePanel>
                                                <ResizableHandle />
                                                <ResizablePanel defaultSize={75}>
                                                    <div className="flex h-full items-center justify-center p-6">
                                                        <span className="font-semibold">Three</span>
                                                    </div>
                                                </ResizablePanel>
                                            </ResizablePanelGroup>
                                        </ResizablePanel>
                                    </ResizablePanelGroup>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Form</h3>
                                    <Form {...form}>
                                        <FormField
                                            control={form.control}
                                            name="example"
                                            render={({ field }) => (
                                                <FormItem>
                                                    <FormLabel>Username</FormLabel>
                                                    <FormControl>
                                                        <Input placeholder="shadcn" {...field} />
                                                    </FormControl>
                                                    <FormDescription>This is your public display name.</FormDescription>
                                                    <FormMessage />
                                                </FormItem>
                                            )}
                                        />
                                    </Form>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Skeleton</h3>
                                    <div className="flex items-center space-x-4">
                                        <Skeleton className="h-12 w-12 rounded-full" />
                                        <div className="space-y-2">
                                            <Skeleton className="h-4 w-[250px]" />
                                            <Skeleton className="h-4 w-[200px]" />
                                        </div>
                                    </div>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Separator</h3>
                                    <div>
                                        <div className="space-y-1">
                                            <h4 className="text-sm font-medium leading-none">Radix Primitives</h4>
                                            <p className="text-sm text-muted-foreground">
                                                An open-source UI component library.
                                            </p>
                                        </div>
                                        <Separator className="my-4" />
                                        <div className="flex h-5 items-center space-x-4 text-sm">
                                            <div>Blog</div>
                                            <Separator orientation="vertical" />
                                            <div>Docs</div>
                                            <Separator orientation="vertical" />
                                            <div>Source</div>
                                        </div>
                                    </div>
                                </div>
                                <div>
                                    <h3 className="text-lg font-medium mb-2">Scroll Area</h3>
                                    <ScrollArea className="h-[200px] w-[350px] rounded-md border p-4">
                                        <div className="space-y-2">
                                            {Array.from({ length: 50 }, (_, i) => (
                                                <div key={i} className="text-sm">
                                                    Item {i + 1}
                                                </div>
                                            ))}
                                        </div>
                                    </ScrollArea>
                                </div>
                            </div>
                        </section>

                        {/* Command */}
                        <section id="command">
                            <h2 className="text-2xl font-semibold mb-6">Command</h2>
                            <Command className="rounded-lg border shadow-md max-w-md">
                                <CommandInput placeholder="Type a command or search..." />
                                <CommandList>
                                    <CommandEmpty>No results found.</CommandEmpty>
                                    <CommandGroup heading="Suggestions">
                                        <CommandItem>
                                            <Mail className="mr-2 h-4 w-4" />
                                            <span>Mail</span>
                                        </CommandItem>
                                        <CommandItem>
                                            <Settings className="mr-2 h-4 w-4" />
                                            <span>Settings</span>
                                        </CommandItem>
                                        <CommandItem>
                                            <User className="mr-2 h-4 w-4" />
                                            <span>Profile</span>
                                        </CommandItem>
                                    </CommandGroup>
                                </CommandList>
                            </Command>
                        </section>
                                </div>
                            </div>
                        </main>
                    </div>
                </div>
            </SidebarProvider>
        </TooltipProvider>
    );
}
