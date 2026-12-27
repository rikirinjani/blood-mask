USE `synthetic`;
CREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_bin) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'zed@example.test'),(2,'Zed@example.test'),(3,'zed@example.test ');
