export const SERVICES = [
  {
    id: 'classic-cut',
    name: 'Classic Cut & Skin Fade',
    duration: '45 phút',
    price: '180.000đ',
    tag: 'Phổ biến nhất',
    description:
      'Tư vấn phom tóc theo dáng mặt, cắt tỉa bằng kéo thủ công kết hợp fade sát chân tóc chuẩn mực, xả gội và tạo kiểu với pomade cao cấp.',
    prompt: 'Cho tôi biết chi tiết dịch vụ Classic Cut & Skin Fade và kiểu này hợp dáng mặt nào?',
  },
  {
    id: 'royal-combo',
    name: 'Combo Hoàng Gia 7 Bước',
    duration: '75 phút',
    price: '320.000đ',
    tag: 'Signature',
    description:
      'Cắt tạo kiểu, cạo râu khăn nóng tinh dầu bạc hà, hút mụn, massage vai gáy thư giãn, gội thảo dược và sấy tạo phom hoàn thiện.',
    prompt: 'Combo Hoàng Gia 7 Bước bao gồm những gì và có cần đặt lịch trước không?',
  },
  {
    id: 'hot-towel-shave',
    name: 'Cạo Râu Khăn Nóng Truyền Thống',
    duration: '30 phút',
    price: '120.000đ',
    tag: 'Thư giãn',
    description:
      'Ủ khăn nóng mở lỗ chân lông, đánh bọt kem cạo gỗ đàn hương, cạo dao lam thủ công êm ái và thoa lotion làm dịu da sau cạo.',
    prompt: 'Dịch vụ cạo râu khăn nóng có phù hợp với da nhạy cảm không?',
  },
  {
    id: 'textured-perm',
    name: 'Uốn Textured / Premlock / Side Part',
    duration: '90 phút',
    price: '450.000đ',
    tag: 'Tạo độ phồng',
    description:
      'Tạo độ phồng tự nhiên, xử lý tóc mỏng hoặc tóc chỉa cứng, giữ nếp bền đẹp từ 2–3 tháng bằng thuốc uốn nhập khẩu Nhật Bản.',
    prompt: 'Tóc mỏng hoặc tóc cứng chỉa thì nên chọn kiểu uốn nào tại tiệm?',
  },
  {
    id: 'luxury-color',
    name: 'Nhuộm Thời Trang & Phủ Bạc',
    duration: '75 phút',
    price: '420.000đ',
    tag: 'Bền màu',
    description:
      'Tông màu nam tính tinh tế (nâu lạnh, khói trầm, ash brown, phủ bạc tự nhiên) kết hợp dưỡng phục hồi keratin bảo vệ sợi tóc.',
    prompt: 'Tiệm có những màu nhuộm nam nào tôn da và dễ chăm sóc?',
  },
  {
    id: 'scalp-detox',
    name: 'Detox Da Đầu & Dưỡng Tóc Chuyên Sâu',
    duration: '40 phút',
    price: '190.000đ',
    tag: 'Chăm sóc',
    description:
      'Làm sạch sâu bã nhờn, gàu và sáp tồn dư, kích thích tuần hoàn máu da đầu giúp chân tóc khỏe và giảm gãy rụng.',
    prompt: 'Da đầu hay đổ dầu và có gàu thì nên chăm sóc thế nào?',
  },
];

export const SIGNATURE_STYLES = [
  {
    name: 'Modern Textured Crop',
    faceShapes: ['Mặt tròn', 'Mặt oval'],
    hairType: 'Tóc dày hoặc trung bình',
    note: 'Tạo lớp cắt layer có độ rối nhẹ tự nhiên, che khuyết điểm trán cao cực tốt.',
    prompt: 'Kiểu tóc Modern Textured Crop có hợp với mặt tròn và tóc hơi mỏng không?',
  },
  {
    name: 'Classic Side Part 7/3',
    faceShapes: ['Mặt vuông', 'Mặt dài', 'Mặt oval'],
    hairType: 'Tóc mềm đến trung bình',
    note: 'Lịch lãm, chuẩn quý ông công sở — dễ biến tấu từ rủ tự nhiên đến vuốt bóng.',
    prompt: 'Kiểu Classic Side Part 7/3 cần độ dài tóc bao nhiêu và tạo kiểu thế nào?',
  },
  {
    name: 'High Skin Fade Pompadour',
    faceShapes: ['Mặt tròn', 'Mặt vuông'],
    hairType: 'Tóc dày, có độ phồng',
    note: 'Hiệu ứng kéo dài khuôn mặt sắc nét với phần fade trắng hai bên và mái vuốt bồng.',
    prompt: 'High Skin Fade Pompadour nên dùng sáp hay pomade nào để giữ nếp cả ngày?',
  },
  {
    name: 'Slick Back Undercut',
    faceShapes: ['Mặt góc cạnh', 'Mặt oval'],
    hairType: 'Tóc thẳng hoặc hơi gợn',
    note: 'Phong thái trưởng thành, mạnh mẽ, tối giản thao tác chải mỗi sáng.',
    prompt: 'Tóc hơi xoăn nhẹ có để được Slick Back Undercut không?',
  },
];

export const MASTER_BARBERS = [
  {
    name: 'Minh Khôi',
    role: 'Founder & Master Barber',
    experience: '10 năm kinh nghiệm',
    specialty: 'Classic Scissor Cut, Side Part & Pompadour',
    initials: 'MK',
  },
  {
    name: 'Hoàng Nam',
    role: 'Senior Fade Specialist',
    experience: '7 năm kinh nghiệm',
    specialty: 'Skin Fade, Burst Fade & Textured Crop',
    initials: 'HN',
  },
  {
    name: 'Đức Anh',
    role: 'Perm & Color Stylist',
    experience: '6 năm kinh nghiệm',
    specialty: 'Uốn Premlock, Down Perm & Nhuộm tông lạnh',
    initials: 'ĐA',
  },
];

export const QUICK_CHAT_PROMPTS = [
  'Mặt tròn nên cắt kiểu tóc nào gọn mặt?',
  'Tóc mỏng và hay bết nên uốn hay cắt kiểu gì?',
  'Bảng giá dịch vụ cắt gội tại tiệm?',
  'Cách chọn sáp vuốt tóc phù hợp chất tóc?',
];
