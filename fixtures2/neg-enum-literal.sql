USE `synthetic`;
CREATE TABLE `t` (`id` int, `email` enum('zed@example.test','other') COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'zed@example.test');
