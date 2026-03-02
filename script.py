#!/usr/bin/env python3
"""
CLI Telegram Client with Chat Export Functionality
Requires: telethon, rich
Install with: pip install telethon rich
"""

import os
import json
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from telethon import TelegramClient, events
from telethon.tl.types import User, Chat, Channel
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, IntPrompt, Confirm
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.text import Text
from rich import print as rprint

console = Console()

class TelegramCLI:
    def __init__(self):
        self.auth_file = ".auth"
        self.client: Optional[TelegramClient] = None
        self.config: Dict[str, Any] = {}
        
    async def load_or_create_auth(self) -> bool:
        """Load existing auth or guide user through setup"""
        if os.path.exists(self.auth_file):
            try:
                with open(self.auth_file, 'r') as f:
                    self.config = json.load(f)
                return True
            except Exception as e:
                console.print(f"[red]Error loading auth file: {e}[/red]")
                return False
        else:
            return await self.setup_auth()
    
    async def setup_auth(self) -> bool:
        """Guide user through Telegram API setup"""
        console.print(Panel.fit(
            "[bold cyan]Welcome to CLI Telegram Client[/bold cyan]\n\n"
            "To use this client, you need to:\n"
            "1. Go to https://my.telegram.org/apps\n"
            "2. Create a new application\n"
            "3. Get your API ID and API Hash",
            title="Setup Required"
        ))
        
        api_id = IntPrompt.ask("Enter your API ID")
        api_hash = Prompt.ask("Enter your API Hash")
        
        self.config = {
            "api_id": api_id,
            "api_hash": api_hash
        }
        
        # Save config
        try:
            with open(self.auth_file, 'w') as f:
                json.dump(self.config, f, indent=2)
            console.print("[green]✓ Configuration saved[/green]")
            return True
        except Exception as e:
            console.print(f"[red]Error saving config: {e}[/red]")
            return False
    
    async def authenticate(self) -> bool:
        """Authenticate with Telegram"""
        try:
            self.client = TelegramClient(
                'telegram_session', 
                self.config['api_id'], 
                self.config['api_hash']
            )
            
            await self.client.start()
            
            if await self.client.is_user_authorized():
                me = await self.client.get_me()
                console.print(f"[green]✓ Authenticated as {me.first_name} {me.last_name or ''}[/green]")
                return True
            else:
                console.print("[yellow]Authentication required...[/yellow]")
                phone = Prompt.ask("Enter your phone number (with country code)")
                await self.client.send_code_request(phone)
                
                code = Prompt.ask("Enter the verification code")
                await self.client.sign_in(phone, code)
                
                me = await self.client.get_me()
                console.print(f"[green]✓ Successfully authenticated as {me.first_name} {me.last_name or ''}[/green]")
                return True
                
        except Exception as e:
            console.print(f"[red]Authentication failed: {e}[/red]")
            return False
    
    async def get_dialogs(self) -> List[tuple]:
        """Get list of chats/dialogs"""
        dialogs = []
        async for dialog in self.client.iter_dialogs():
            entity = dialog.entity
            if isinstance(entity, User):
                name = f"{entity.first_name} {entity.last_name or ''}".strip()
                chat_type = "User"
            elif isinstance(entity, Chat):
                name = entity.title
                chat_type = "Group"
            elif isinstance(entity, Channel):
                name = entity.title
                chat_type = "Channel" if entity.broadcast else "Supergroup"
            else:
                continue
                
            dialogs.append((dialog.id, name, chat_type, entity))
        
        return dialogs
    
    def display_chats(self, dialogs: List[tuple], title: str = "Available Chats") -> None:
        """Display chats in a formatted table"""
        table = Table(title=title)
        table.add_column("Index", style="cyan", no_wrap=True)
        table.add_column("Chat ID", style="magenta", no_wrap=True)
        table.add_column("Name", style="green")
        table.add_column("Type", style="yellow")
        
        for i, (chat_id, name, chat_type, entity) in enumerate(dialogs, 1):
            table.add_row(str(i), str(chat_id), name[:50], chat_type)
        
        console.print(table)
    
    def filter_chats(self, dialogs: List[tuple], search_term: str) -> List[tuple]:
        """Filter chats based on search term"""
        if not search_term.strip():
            return dialogs
        
        search_term = search_term.lower()
        filtered = []
        
        for dialog in dialogs:
            chat_id, name, chat_type, entity = dialog
            if (search_term in name.lower() or 
                search_term in chat_type.lower()):
                filtered.append(dialog)
        
        return filtered
    
    async def export_chat(self) -> None:
        """Export chat messages"""
        console.print(Panel.fit("[bold blue]Chat Export[/bold blue]", title="Export"))
        
        # Get dialogs
        with console.status("[bold green]Loading chats..."):
            all_dialogs = await self.get_dialogs()
        
        if not all_dialogs:
            console.print("[red]No chats found![/red]")
            return
        
        # Search/Filter functionality
        dialogs = all_dialogs
        while True:
            # Display current chats
            if dialogs == all_dialogs:
                self.display_chats(dialogs, f"Available Chats ({len(dialogs)} total)")
            else:
                self.display_chats(dialogs, f"Filtered Chats ({len(dialogs)} of {len(all_dialogs)})")
            
            console.print("\n[cyan]Options:[/cyan]")
            console.print("• Enter chat number to select")
            console.print("• Type 's' to search/filter chats")
            console.print("• Type 'r' to reset filter")
            console.print("• Type 'q' to quit")
            
            user_input = Prompt.ask("\nYour choice").strip()
            
            if user_input.lower() == 'q':
                return
            elif user_input.lower() == 's':
                search_term = Prompt.ask("Enter search term (name or type)")
                filtered_dialogs = self.filter_chats(all_dialogs, search_term)
                
                if not filtered_dialogs:
                    console.print("[yellow]No chats match your search. Try again.[/yellow]")
                    Prompt.ask("Press Enter to continue...")
                else:
                    dialogs = filtered_dialogs
                continue
            elif user_input.lower() == 'r':
                dialogs = all_dialogs
                console.print("[green]Filter reset - showing all chats[/green]")
                continue
            else:
                # Try to parse as chat selection
                try:
                    chat_index = int(user_input) - 1
                    if 0 <= chat_index < len(dialogs):
                        break
                    else:
                        console.print(f"[red]Invalid selection! Please enter 1-{len(dialogs)}[/red]")
                except ValueError:
                    console.print("[red]Invalid input! Enter a number, 's', 'r', or 'q'[/red]")
        
        selected_chat = dialogs[chat_index]
        chat_id, chat_name, chat_type, entity = selected_chat
        
        console.print(f"\n[green]✓ Selected: {chat_name} ({chat_type})[/green]")
        
        # Message count selection
        console.print("\n[cyan]Export Options:[/cyan]")
        console.print("• Enter a number for specific message count")
        console.print("• Type 'all' to export ALL messages (may take time)")
        
        while True:
            user_input = Prompt.ask("Number of messages to export (or 'all')", default="100")
            
            if user_input.lower() == 'all':
                message_count = None  # None means all messages
                console.print("[yellow]⚠️  Exporting ALL messages - this may take a while for large chats![/yellow]")
                if not Confirm.ask("Continue with full export?"):
                    continue
                break
            else:
                try:
                    message_count = int(user_input)
                    if message_count > 0:
                        break
                    else:
                        console.print("[red]Please enter a positive number or 'all'[/red]")
                except ValueError:
                    console.print("[red]Please enter a valid number or 'all'[/red]")
        
        # Export messages
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"chat_export_{chat_name.replace(' ', '_').replace('/', '_')}_{timestamp}.txt"
        
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                if message_count is None:
                    task = progress.add_task("Exporting ALL messages...", total=None)
                else:
                    task = progress.add_task(f"Exporting {message_count} messages...", total=None)
                
                messages = []
                async for message in self.client.iter_messages(entity, limit=message_count):
                    if message.text:  # Only text messages
                        timestamp_str = message.date.strftime("%Y-%m-%d %H:%M:%S")
                        sender_name = "Unknown"
                        
                        if message.sender:
                            if hasattr(message.sender, 'first_name'):
                                sender_name = f"{message.sender.first_name} {message.sender.last_name or ''}".strip()
                            elif hasattr(message.sender, 'title'):
                                sender_name = message.sender.title
                            elif hasattr(message.sender, 'username'):
                                sender_name = message.sender.username or "Unknown"
                        
                        messages.append({
                            'timestamp': timestamp_str,
                            'sender': sender_name,
                            'message': message.text
                        })
                
                # Sort messages by timestamp (oldest first)
                messages.sort(key=lambda x: x['timestamp'])
                
                # Write to file
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(f"Chat Export: {chat_name} ({chat_type})\n")
                    f.write(f"Export Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"Total Messages: {len(messages)}\n")
                    f.write("=" * 80 + "\n\n")
                    
                    for msg in messages:
                        f.write(f"[{msg['timestamp']}] {msg['sender']}: {msg['message']}\n\n")
                
                progress.update(task, completed=True)
            
            if message_count is None:
                console.print(f"[green]✓ Exported ALL {len(messages)} messages to '{filename}'[/green]")
            else:
                console.print(f"[green]✓ Exported {len(messages)} messages to '{filename}'[/green]")
            
        except Exception as e:
            console.print(f"[red]Export failed: {e}[/red]")
    
    async def main_menu(self) -> None:
        """Main application menu"""
        while True:
            console.clear()
            console.print(Panel.fit(
                "[bold cyan]CLI Telegram Client[/bold cyan]\n\n"
                "1. Export Chat\n"
                "2. Exit",
                title="Main Menu"
            ))
            
            choice = Prompt.ask("Select option", choices=["1", "2"], default="1")
            
            if choice == "1":
                await self.export_chat()
                Prompt.ask("\nPress Enter to continue...")
            elif choice == "2":
                if Confirm.ask("Are you sure you want to exit?"):
                    break
    
    async def run(self) -> None:
        """Main application entry point"""
        console.print(Panel.fit(
            "[bold green]CLI Telegram Client[/bold green]",
            subtitle="Starting up..."
        ))
        
        # Load or create authentication
        if not await self.load_or_create_auth():
            console.print("[red]Failed to setup authentication[/red]")
            return
        
        # Authenticate with Telegram
        if not await self.authenticate():
            console.print("[red]Failed to authenticate with Telegram[/red]")
            return
        
        try:
            await self.main_menu()
        finally:
            if self.client:
                await self.client.disconnect()
                console.print("[yellow]Disconnected from Telegram[/yellow]")

async def main():
    """Application entry point"""
    try:
        app = TelegramCLI()
        await app.run()
    except KeyboardInterrupt:
        console.print("\n[yellow]Application interrupted by user[/yellow]")
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")

if __name__ == "__main__":
    asyncio.run(main())
