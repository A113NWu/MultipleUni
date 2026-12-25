package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"github.com/egoist/mygo"
)

const (
	appTitle         = "MultipleUni"
	defaultServerURL = "https://a113ntechnology.us.ci"
	configDirName    = "MultipleUni"
	configFileName   = "config.json"
)

// config is persisted as %APPDATA%\MultipleUni\config.json on Windows
// (os.UserConfigDir()/MultipleUni/config.json on every platform).
type config struct {
	ServerURL string `json:"server_url"`
}

// State describes the current server settings for the embedded pages.
type State struct {
	ServerURL  string `json:"serverUrl"`
	DefaultURL string `json:"defaultUrl"`
}

// Controller is bound to the embedded frontend (offline and settings pages)
// as the "MultipleUni" service.
type Controller struct {
	mu          sync.Mutex
	serverURL   string
	mainWin     *mygo.Window
	settingsWin *mygo.Window
}

// State returns the current and default server addresses.
func (c *Controller) State() State {
	return State{
		ServerURL:  c.currentServerURL(),
		DefaultURL: defaultServerURL,
	}
}

// currentServerURL returns the active server address.
func (c *Controller) currentServerURL() string {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.serverURL
}

// Retry probes the current server and navigates the calling window to it
// when it answers. It returns false when the server is still unreachable.
func (c *Controller) Retry(ctx context.Context) bool {
	win := mygo.CallerWindow(ctx)
	if win == nil {
		win = c.mainWindow()
	}
	if win == nil || win.Page() == nil {
		return false
	}
	serverURL := c.currentServerURL()
	if !reachable(serverURL) {
		return false
	}
	c.loadServer(win, serverURL)
	return true
}

// SetServer validates and persists a new server address, then loads it in
// the main window. It returns the normalized address.
func (c *Controller) SetServer(raw string) (string, error) {
	serverURL, err := normalizeServerURL(raw)
	if err != nil {
		return "", err
	}
	if err := saveConfig(config{ServerURL: serverURL}); err != nil {
		// Still switch for this session when the config file cannot be written.
		log.Printf("[WARN] cannot save %s: %v", configFileName, err)
	}
	c.mu.Lock()
	c.serverURL = serverURL
	mainWin := c.mainWin
	c.mu.Unlock()
	if mainWin != nil {
		c.loadServer(mainWin, serverURL)
	}
	return serverURL, nil
}

// OpenSettings opens the server address dialog window.
func (c *Controller) OpenSettings() {
	c.openSettings(c.mainWindow())
}

func (c *Controller) mainWindow() *mygo.Window {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.mainWin
}

func (c *Controller) homeURL() string {
	return strings.TrimRight(c.currentServerURL(), "/") + "/"
}

func (c *Controller) downloadURL() string {
	return strings.TrimRight(c.currentServerURL(), "/") + "/download"
}

// clientURL marks the initial page load as coming from the Windows client
// so the server can remember that this user has the desktop app installed.
func clientURL(serverURL string) string {
	u := strings.TrimRight(serverURL, "/")
	sep := "?"
	if strings.Contains(u, "?") {
		sep = "&"
	}
	return u + sep + "client=windows"
}

// loadServer loads serverURL in win and watches whether it is reachable so
// an unreachable server ends on the embedded offline page.
func (c *Controller) loadServer(win *mygo.Window, serverURL string) {
	if win == nil || win.Page() == nil {
		return
	}
	if err := win.Page().LoadURL(clientURL(serverURL)); err != nil {
		log.Printf("[WARN] cannot load %s: %v", serverURL, err)
		return
	}
	go c.watchReachability(win, serverURL)
}

// navigate loads targetURL (a page of the current server) and falls back to
// the offline page when the server does not answer.
func (c *Controller) navigate(win *mygo.Window, targetURL string) {
	if win == nil || win.Page() == nil {
		return
	}
	if err := win.Page().LoadURL(targetURL); err != nil {
		log.Printf("[WARN] cannot load %s: %v", targetURL, err)
		return
	}
	go c.watchReachability(win, c.currentServerURL())
}

func (c *Controller) watchReachability(win *mygo.Window, serverURL string) {
	for attempt := 0; attempt < 2; attempt++ {
		if c.currentServerURL() != serverURL {
			return
		}
		if reachable(serverURL) {
			return
		}
		if attempt == 0 {
			time.Sleep(time.Second)
		}
	}
	if c.currentServerURL() != serverURL {
		return
	}
	p := win.Page()
	if p == nil {
		return
	}
	if isLocalPage(p.URL()) {
		return
	}
	if err := p.LoadURL("/"); err != nil {
		log.Printf("[WARN] cannot load offline page: %v", err)
	}
}

func isLocalPage(rawURL string) bool {
	u, err := url.Parse(rawURL)
	if err != nil {
		return false
	}
	switch strings.ToLower(u.Scheme) {
	case "mygo", "file", "about":
		return true
	}
	return strings.EqualFold(u.Host, "mygo.localhost")
}

func (c *Controller) openSettings(parent *mygo.Window) {
	c.mu.Lock()
	existing := c.settingsWin
	c.mu.Unlock()
	if existing != nil {
		existing.Show()
		existing.Focus()
		return
	}

	win := mygo.NewWindow(mygo.WindowOptions{
		Title:           "切换服务器地址",
		Width:           600,
		Height:          340,
		MinWidth:        500,
		MinHeight:       300,
		Parent:          parent,
		Modal:           parent != nil,
		DisableResize:   true,
		DisableMaximize: true,
		BackgroundColor: "#0e0e10",
		URL:             "/settings.html",
	})
	if p := win.Page(); p != nil {
		p.OnPageTitleUpdated(func(e *mygo.TitleEvent) { e.PreventDefault() })
	}
	win.OnClosed(func() {
		c.mu.Lock()
		if c.settingsWin == win {
			c.settingsWin = nil
		}
		c.mu.Unlock()
	})
	c.mu.Lock()
	c.settingsWin = win
	c.mu.Unlock()
}

func buildMenu(c *Controller, mainWin *mygo.Window) *mygo.Menu {
	target := func(win *mygo.Window) *mygo.Window {
		if win != nil {
			return win
		}
		if w := c.mainWindow(); w != nil {
			return w
		}
		return mainWin
	}
	return mygo.NewMenu([]*mygo.MenuItem{
		{Label: appTitle, Submenu: []*mygo.MenuItem{
			{Label: "返回首页", Click: func(_ *mygo.MenuItem, win *mygo.Window) {
				c.navigate(target(win), c.homeURL())
			}},
			{Label: "打开下载中心", Click: func(_ *mygo.MenuItem, win *mygo.Window) {
				c.navigate(target(win), c.downloadURL())
			}},
			{Label: "重新加载", Accelerator: "CmdOrCtrl+R", Click: func(_ *mygo.MenuItem, win *mygo.Window) {
				if w := target(win); w != nil && w.Page() != nil {
					w.Page().Reload()
				}
			}},
			mygo.Separator(),
			{Label: "切换服务器地址…", Click: func(_ *mygo.MenuItem, win *mygo.Window) {
				c.openSettings(target(win))
			}},
			mygo.Separator(),
			{Label: "退出", Accelerator: "CmdOrCtrl+Q", Click: func(*mygo.MenuItem, *mygo.Window) {
				mygo.App.Quit()
			}},
		}},
	})
}

// resolveInitialServerURL applies the precedence: CLI argument, then
// MULTIPLEUNI_URL, then the saved config file, then the default server.
func resolveInitialServerURL() string {
	if len(os.Args) > 1 {
		if s, err := normalizeServerURL(os.Args[1]); err == nil {
			return s
		} else if strings.TrimSpace(os.Args[1]) != "" {
			log.Printf("[WARN] ignoring CLI server URL %q: %v", os.Args[1], err)
		}
	}
	if raw := strings.TrimSpace(os.Getenv("MULTIPLEUNI_URL")); raw != "" {
		if s, err := normalizeServerURL(raw); err == nil {
			return s
		} else {
			log.Printf("[WARN] ignoring MULTIPLEUNI_URL %q: %v", raw, err)
		}
	}
	cfg, err := loadConfig()
	switch {
	case err != nil && !errors.Is(err, os.ErrNotExist):
		log.Printf("[WARN] cannot read config: %v", err)
	case err == nil && strings.TrimSpace(cfg.ServerURL) != "":
		if s, err := normalizeServerURL(cfg.ServerURL); err == nil {
			return s
		} else {
			log.Printf("[WARN] ignoring saved server URL %q: %v", cfg.ServerURL, err)
		}
	}
	return defaultServerURL
}

func configPath() (string, error) {
	dir, err := os.UserConfigDir()
	if err != nil {
		return "", err
	}
	return filepath.Join(dir, configDirName, configFileName), nil
}

func loadConfig() (config, error) {
	var cfg config
	path, err := configPath()
	if err != nil {
		return cfg, err
	}
	data, err := os.ReadFile(path)
	if err != nil {
		return cfg, err
	}
	if err := json.Unmarshal(data, &cfg); err != nil {
		return cfg, fmt.Errorf("%s: %w", path, err)
	}
	return cfg, nil
}

func saveConfig(cfg config) error {
	path, err := configPath()
	if err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	data, err := json.MarshalIndent(cfg, "", "  ")
	if err != nil {
		return err
	}
	data = append(data, '\n')
	return os.WriteFile(path, data, 0o644)
}

// normalizeServerURL turns user input such as "192.168.1.10:8081" into a
// clean http(s) base URL without a trailing slash.
func normalizeServerURL(raw string) (string, error) {
	s := strings.TrimSpace(raw)
	if s == "" {
		return "", errors.New("服务器地址不能为空")
	}
	if !strings.Contains(s, "://") {
		host := s
		if i := strings.IndexAny(host, "/?#"); i >= 0 {
			host = host[:i]
		}
		if isLocalHost(host) {
			s = "http://" + s
		} else {
			s = "https://" + s
		}
	}
	u, err := url.Parse(s)
	if err != nil || u.Host == "" || (u.Scheme != "http" && u.Scheme != "https") {
		return "", errors.New("请输入有效的服务器地址，例如 https://a113ntechnology.us.ci 或 http://192.168.1.10:8081")
	}
	u.User = nil
	u.RawQuery = ""
	u.Fragment = ""
	u.Path = strings.TrimRight(u.Path, "/")
	u.RawPath = ""
	return u.String(), nil
}

func isLocalHost(hostport string) bool {
	host := hostport
	if h, _, err := net.SplitHostPort(hostport); err == nil {
		host = h
	}
	host = strings.Trim(host, "[]")
	if strings.EqualFold(host, "localhost") {
		return true
	}
	ip := net.ParseIP(host)
	if ip == nil {
		return false
	}
	return ip.IsLoopback() || ip.IsPrivate() || ip.IsLinkLocalUnicast()
}

// reachable reports whether serverURL answers HTTP with a non-5xx status.
func reachable(serverURL string) bool {
	ctx, cancel := context.WithTimeout(context.Background(), 4*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, strings.TrimRight(serverURL, "/")+"/", nil)
	if err != nil {
		return false
	}
	req.Header.Set("User-Agent", "MultipleUni-Desktop/1.0")
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		return false
	}
	defer resp.Body.Close()
	_, _ = io.Copy(io.Discard, io.LimitReader(resp.Body, 64<<10))
	return resp.StatusCode < 500
}

func main() {
	ctrl := &Controller{serverURL: resolveInitialServerURL()}
	mygo.BindAs("MultipleUni", ctrl)

	mygo.App.WhenReady(func() {
		work := mygo.Screen.PrimaryDisplay().WorkArea
		width := int(float64(work.Width) * 0.9)
		height := int(float64(work.Height) * 0.9)
		if width < 900 {
			width = 900
		}
		if height < 600 {
			height = 600
		}
		if work.Width > 0 && width > work.Width {
			width = work.Width
		}
		if work.Height > 0 && height > work.Height {
			height = work.Height
		}

		serverURL := ctrl.currentServerURL()
		win := mygo.NewWindow(mygo.WindowOptions{
			Title:           appTitle,
			Width:           width,
			Height:          height,
			MinWidth:        900,
			MinHeight:       600,
			StateKey:        "multipleuni-main",
			BackgroundColor: "#0e0e10",
			URL:             clientURL(serverURL),
		})
		ctrl.mu.Lock()
		ctrl.mainWin = win
		ctrl.mu.Unlock()
		if p := win.Page(); p != nil {
			p.OnPageTitleUpdated(func(e *mygo.TitleEvent) { e.PreventDefault() })
		}
		win.OnClosed(func() {
			ctrl.mu.Lock()
			if ctrl.mainWin == win {
				ctrl.mainWin = nil
			}
			ctrl.mu.Unlock()
		})
		win.SetMenu(buildMenu(ctrl, win))
		go ctrl.watchReachability(win, serverURL)
	})

	if err := mygo.App.Run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
