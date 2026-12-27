USE `synthetic`;
CREATE TABLE `t` (`id` int, `name` varchar(100) COLLATE utf8mb4_general_ci, `note` text COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'O\'Brien O\'Neil Example',_binary'call O\'Brien O''Neil Example ok');
