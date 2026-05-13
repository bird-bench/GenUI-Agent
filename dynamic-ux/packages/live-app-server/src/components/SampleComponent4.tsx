import React from 'react';
import { submitData } from '../api';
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

export function SampleComponent4() {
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
}
