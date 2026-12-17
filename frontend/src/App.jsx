import { useEffect, useState } from 'react';
import {
  ArrowRight,
  Calendar,
  CheckCircle2,
  Clock,
  Instagram,
  MapPin,
  MessageSquare,
  Phone,
  Scissors,
  ShieldCheck,
  Sparkles,
  Star,
} from 'lucide-react';
import AdminPage from './components/AdminPage';
import ChatBubble from './components/ChatBubble';
import {
  MASTER_BARBERS,
  SERVICES,
  SIGNATURE_STYLES,
} from './data/barberData';

export default function App() {
  const [pathname, setPathname] = useState(() => window.location.pathname);
  const [chatOpen, setChatOpen] = useState(false);
  const [externalPrompt, setExternalPrompt] = useState('');

  useEffect(() => {
    const onPopState = () => setPathname(window.location.pathname);
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  function navigateTo(nextPath) {
    if (window.location.pathname !== nextPath) {
      window.history.pushState({}, '', nextPath);
    }
    setPathname(nextPath);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  const [booking, setBooking] = useState({
    name: '',
    phone: '',
    service: SERVICES[0].name,
    date: '',
    time: '10:00',
    note: '',
  });
  const [bookingSubmitted, setBookingSubmitted] = useState(false);

  function askConsultant(prompt) {
    setExternalPrompt(prompt);
    setChatOpen(true);
  }

  function handleBookingSubmit(e) {
    e.preventDefault();
    if (!booking.name.trim() || !booking.phone.trim()) return;
    setBookingSubmitted(true);
  }

  if (pathname.startsWith('/admin')) {
    return <AdminPage onNavigateHome={() => navigateTo('/')} />;
  }

  return (
    <div className="page-shell">
      {/* ── Navigation ── */}
      <header className="navbar">
        <div className="container nav-inner">
          <a href="#top" className="brand-mark">
            <span className="brand-icon">
              <Scissors size={16} />
            </span>
            <div>
              <span className="brand-name">THE CROWN</span>
              <span className="brand-sub">BARBER HOUSE · EST. 2018</span>
            </div>
          </a>

          <nav className="nav-links" aria-label="Điều hướng chính">
            <a href="#services">Dịch vụ</a>
            <a href="#styles">Kiểu tóc</a>
            <a href="#barbers">Nghệ nhân</a>
            <a href="#booking">Đặt lịch</a>
          </nav>

          <div className="nav-actions">
            <button
              type="button"
              className="btn-ghost"
              onClick={() => setChatOpen(true)}
            >
              <Sparkles size={15} />
              <span>Tư vấn tóc AI</span>
            </button>
            <a href="#booking" className="btn-primary">
              Đặt lịch ngay
            </a>
          </div>
        </div>
      </header>

      <main id="top">
        {/* ── Hero Section ── */}
        <section className="hero-section">
          <div className="hero-bg-media" aria-hidden="true">
            <img
              src="/images/hero-barber.jpg"
              alt=""
              className="hero-bg-img"
            />
            <div className="hero-scrim" />
          </div>

          <div className="container hero-content">
            <div className="hero-eyebrow">
              <span className="eyebrow-line" />
              <span>THE CROWN BARBER HOUSE · SAIGON</span>
            </div>

            <h1 className="hero-title">
              Nghệ Thuật Cắt Tóc
              <br />
              <em>Chuẩn Mực Quý Ông</em>
            </h1>

            <p className="hero-description">
              Kết hợp kỹ nghệ cắt kéo cổ điển, đường fade sắc nét và không gian thư giãn
              đậm chất di sản. Không chắc kiểu tóc nào hợp dáng mặt? Hỏi ngay Chuyên Gia
              Tư Vấn Tóc AI của chúng tôi.
            </p>

            <div className="hero-cta-row">
              <a href="#booking" className="btn-primary btn-lg">
                <span>Đặt lịch cắt tóc</span>
                <ArrowRight size={17} />
              </a>
              <button
                type="button"
                className="btn-outline btn-lg"
                onClick={() =>
                  askConsultant('Hãy tư vấn giúp tôi kiểu tóc nam đẹp và phù hợp nhất hiện nay.')
                }
              >
                <MessageSquare size={17} />
                <span>Hỏi chuyên gia tư vấn tóc</span>
              </button>
            </div>

            <div className="hero-stats">
              <div className="stat-item">
                <strong>8+</strong>
                <span>Năm kinh nghiệm</span>
              </div>
              <div className="stat-divider" />
              <div className="stat-item">
                <strong>12.000+</strong>
                <span>Quý ông tin chọn</span>
              </div>
              <div className="stat-divider" />
              <div className="stat-item">
                <strong>4.9 ★</strong>
                <span>Đánh giá trên Google</span>
              </div>
            </div>
          </div>
        </section>

        {/* ── Services & Pricing ── */}
        <section id="services" className="section">
          <div className="container">
            <div className="section-header">
              <span className="section-kicker">BẢNG GIÁ & DỊCH VỤ</span>
              <h2 className="section-title">Trải Nghiệm Chăm Sóc Toàn Diện</h2>
              <p className="section-subtitle">
                Mỗi lượt cắt đều bắt đầu từ bước phân tích dáng mặt, mật độ tóc và phong
                cách cá nhân của bạn.
              </p>
            </div>

            <div className="services-grid">
              {SERVICES.map((service) => (
                <article key={service.id} className="service-card">
                  <div className="service-card-top">
                    <span className="service-tag">{service.tag}</span>
                    <span className="service-duration">
                      <Clock size={13} />
                      {service.duration}
                    </span>
                  </div>

                  <h3 className="service-name">{service.name}</h3>
                  <p className="service-desc">{service.description}</p>

                  <div className="service-card-footer">
                    <span className="service-price">{service.price}</span>
                    <button
                      type="button"
                      className="link-action"
                      onClick={() => askConsultant(service.prompt)}
                    >
                      <span>Hỏi chuyên gia</span>
                      <ArrowRight size={14} />
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* ── Signature Styles Lookbook ── */}
        <section id="styles" className="section section-alt">
          <div className="container styles-layout">
            <div className="styles-visual">
              <div className="styles-photo-frame">
                <img
                  src="/images/hero-barber.jpg"
                  alt="Không gian và kỹ nghệ cắt tóc tại The Crown Barber House"
                  className="styles-photo"
                />
                <div className="styles-photo-overlay">
                  <span>PRECISION SCISSOR &amp; FADE CRAFT</span>
                </div>
              </div>
              <div className="styles-caption-card">
                <div className="styles-caption-badge">
                  <Sparkles size={14} />
                  <span>Tư vấn cá nhân hóa bằng RAG AI</span>
                </div>
                <p>
                  Mô tả dáng mặt (tròn, vuông, dài, trái xoan) hoặc chất tóc của bạn trong
                  hộp chat để nhận gợi ý chuẩn theo cẩm nang tạo kiểu của tiệm.
                </p>
                <button
                  type="button"
                  className="btn-primary btn-sm"
                  onClick={() => setChatOpen(true)}
                >
                  Mở hộp tư vấn ngay
                </button>
              </div>
            </div>

            <div className="styles-list-col">
              <span className="section-kicker">SIGNATURE LOOKBOOK</span>
              <h2 className="section-title">Những Kiểu Tóc Đặc Trưng</h2>
              <p className="section-subtitle left">
                Chọn kiểu tóc bạn thích và nhấn hỏi chuyên gia để xem có phù hợp với chất
                tóc của mình không.
              </p>

              <div className="style-cards">
                {SIGNATURE_STYLES.map((style) => (
                  <div key={style.name} className="style-row-card">
                    <div className="style-row-head">
                      <h3>{style.name}</h3>
                      <button
                        type="button"
                        className="style-ask-btn"
                        onClick={() => askConsultant(style.prompt)}
                      >
                        Tư vấn kiểu này
                      </button>
                    </div>
                    <p className="style-row-note">{style.note}</p>
                    <div className="style-chips">
                      {style.faceShapes.map((shape) => (
                        <span key={shape} className="style-chip">
                          {shape}
                        </span>
                      ))}
                      <span className="style-chip muted">{style.hairType}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* ── Master Barbers ── */}
        <section id="barbers" className="section">
          <div className="container">
            <div className="section-header">
              <span className="section-kicker">ĐỘI NGŨ NGHỆ NHÂN</span>
              <h2 className="section-title">Những Bàn Tay Tạo Nên Khác Biệt</h2>
              <p className="section-subtitle">
                Tận tâm trong từng đường kéo, am hiểu cấu trúc tóc nam châu Á.
              </p>
            </div>

            <div className="barbers-grid">
              {MASTER_BARBERS.map((barber) => (
                <article key={barber.name} className="barber-card">
                  <div className="barber-monogram">{barber.initials}</div>
                  <div className="barber-info">
                    <span className="barber-role">{barber.role}</span>
                    <h3 className="barber-name">{barber.name}</h3>
                    <p className="barber-exp">{barber.experience}</p>
                    <p className="barber-spec">Chuyên môn: {barber.specialty}</p>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* ── Booking & Contact ── */}
        <section id="booking" className="section section-alt">
          <div className="container booking-grid">
            <div className="booking-info">
              <span className="section-kicker">ĐẶT LỊCH HẸN</span>
              <h2 className="section-title">Giữ Ghế Trước, Không Chờ Đợi</h2>
              <p className="section-subtitle left">
                Đặt lịch trước để chúng tôi chuẩn bị nghệ nhân phù hợp nhất và phục vụ bạn
                đúng giờ.
              </p>

              <div className="info-list">
                <div className="info-item">
                  <MapPin size={18} />
                  <div>
                    <strong>Địa chỉ</strong>
                    <span>88 Lý Tự Trọng, Phường Bến Thành, Quận 1, TP.HCM</span>
                  </div>
                </div>
                <div className="info-item">
                  <Clock size={18} />
                  <div>
                    <strong>Giờ mở cửa</strong>
                    <span>Thứ 2 – Chủ Nhật: 09:00 – 21:00</span>
                  </div>
                </div>
                <div className="info-item">
                  <Phone size={18} />
                  <div>
                    <strong>Hotline đặt lịch</strong>
                    <span>0909 888 666</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="booking-form-card">
              {bookingSubmitted ? (
                <div className="booking-success">
                  <CheckCircle2 size={44} className="success-icon" />
                  <h3>Đã Ghi Nhận Lịch Hẹn!</h3>
                  <p>
                    Cảm ơn <strong>{booking.name}</strong>. Chúng tôi đã giữ lịch dịch vụ{' '}
                    <strong>{booking.service}</strong> lúc <strong>{booking.time}</strong>
                    {booking.date ? ` ngày ${booking.date}` : ''} và sẽ liên hệ xác nhận
                    qua số <strong>{booking.phone}</strong>.
                  </p>
                  <button
                    type="button"
                    className="btn-outline"
                    onClick={() => {
                      setBookingSubmitted(false);
                      setBooking((prev) => ({ ...prev, name: '', phone: '', note: '' }));
                    }}
                  >
                    Đặt thêm lịch khác
                  </button>
                </div>
              ) : (
                <form className="booking-form" onSubmit={handleBookingSubmit}>
                  <div className="form-row-2">
                    <label className="form-field">
                      <span>Họ và tên *</span>
                      <input
                        type="text"
                        required
                        placeholder="Nguyễn Văn A"
                        value={booking.name}
                        onChange={(e) =>
                          setBooking((prev) => ({ ...prev, name: e.target.value }))
                        }
                      />
                    </label>
                    <label className="form-field">
                      <span>Số điện thoại *</span>
                      <input
                        type="tel"
                        required
                        placeholder="0909 xxx xxx"
                        value={booking.phone}
                        onChange={(e) =>
                          setBooking((prev) => ({ ...prev, phone: e.target.value }))
                        }
                      />
                    </label>
                  </div>

                  <label className="form-field">
                    <span>Chọn dịch vụ</span>
                    <select
                      value={booking.service}
                      onChange={(e) =>
                        setBooking((prev) => ({ ...prev, service: e.target.value }))
                      }
                    >
                      {SERVICES.map((s) => (
                        <option key={s.id} value={s.name}>
                          {s.name} — {s.price}
                        </option>
                      ))}
                    </select>
                  </label>

                  <div className="form-row-2">
                    <label className="form-field">
                      <span>Ngày hẹn</span>
                      <input
                        type="date"
                        value={booking.date}
                        onChange={(e) =>
                          setBooking((prev) => ({ ...prev, date: e.target.value }))
                        }
                      />
                    </label>
                    <label className="form-field">
                      <span>Khung giờ</span>
                      <select
                        value={booking.time}
                        onChange={(e) =>
                          setBooking((prev) => ({ ...prev, time: e.target.value }))
                        }
                      >
                        {['09:00', '10:00', '11:00', '14:00', '16:00', '18:00', '19:30'].map(
                          (slot) => (
                            <option key={slot} value={slot}>
                              {slot}
                            </option>
                          )
                        )}
                      </select>
                    </label>
                  </div>

                  <label className="form-field">
                    <span>Ghi chú kiểu tóc (tùy chọn)</span>
                    <textarea
                      rows={3}
                      placeholder="Ví dụ: muốn cắt gọn hai bên, giữ phần mái dài..."
                      value={booking.note}
                      onChange={(e) =>
                        setBooking((prev) => ({ ...prev, note: e.target.value }))
                      }
                    />
                  </label>

                  <button type="submit" className="btn-primary btn-full">
                    <Calendar size={16} />
                    <span>Xác nhận đặt lịch</span>
                  </button>
                </form>
              )}
            </div>
          </div>
        </section>
      </main>

      {/* ── Footer ── */}
      <footer className="footer">
        <div className="container footer-inner">
          <div className="footer-brand">
            <span className="brand-name">THE CROWN BARBER HOUSE</span>
            <p>
              Nghệ thuật cắt tóc và chăm sóc quý ông chuẩn mực. Hỗ trợ tư vấn kiểu tóc
              24/7 bởi trợ lý AI kết nối trực tiếp kho tri thức của tiệm.
            </p>
          </div>
          <div className="footer-meta">
            <div className="footer-rating">
              <Star size={14} fill="currentColor" />
              <span>4.9/5 từ hơn 1.400 đánh giá</span>
            </div>
            <div className="footer-socials">
              <a href="#top" aria-label="Instagram">
                <Instagram size={17} />
              </a>
              <button
                type="button"
                className="footer-chat-link"
                onClick={() => setChatOpen(true)}
              >
                <MessageSquare size={15} />
                <span>Chat với chuyên gia tóc</span>
              </button>
              <a
                href="/admin"
                className="footer-admin-link"
                onClick={(e) => {
                  e.preventDefault();
                  navigateTo('/admin');
                }}
              >
                <ShieldCheck size={14} />
                <span>Admin</span>
              </a>
            </div>
          </div>
        </div>
      </footer>

      {/* ── Floating RAG Hair Consultant Chat Bubble ── */}
      <ChatBubble
        isOpen={chatOpen}
        onToggle={() => setChatOpen((prev) => !prev)}
        externalPrompt={externalPrompt}
        onExternalPromptConsumed={() => setExternalPrompt('')}
      />
    </div>
  );
}
